"""Run the whole ShelfReach pipeline and write metrics.json.

    config -> validate -> load (DQ + star schema) -> KPIs (SQL) -> route optimiser -> reports

Usage:
    python -m shelfreach.pipeline                  # uses committed sample + config
    python -m shelfreach.pipeline --regenerate     # rebuild SYNTHETIC layer first
    python -m shelfreach.pipeline --rebuild-sample # re-cut the real sample (needs data/raw)

Every number in metrics.json comes from this run - nothing is hand-entered.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone

import pandas as pd

from shelfreach import charts, config, kpis, load, routing
from shelfreach.db import get_engine
from shelfreach.paths import METRICS_FILE, OUTPUT_DIR, PRIMARY_SHIPMENTS, ROOT, SALES_SAMPLE, VISIT_LOG


def _step(n: int, title: str) -> None:
    print(f"\n[{n}/6] {title}")


def run(
    rebuild_sample: bool = False, regenerate: bool = False, time_limit_s: float = 1.0, engine_url: str | None = None
) -> dict:
    t0 = time.time()
    if rebuild_sample:
        from shelfreach import data_download, sample

        data_download.download()
        sample.build_sample()
    if regenerate or rebuild_sample:
        from shelfreach import synth

        synth.generate()

    _step(1, "Load account setup (config/*.yaml)")
    setup = config.load_setup()
    print(
        f"  {len(setup['territories'])} territories, {len(setup['distributors'])} distributors, "
        f"{len(setup['outlets'])} outlets, {len(setup['skus'])} SKUs, {len(setup['reps'])} reps, "
        f"{len(setup['beats'])} beats"
    )

    _step(2, "Validate configuration")
    report = config.validate_setup(setup)
    print("  " + report.summary().replace("\n", "\n  "))
    if not report.ok:
        print("  Fix the config errors above before loading.")
        sys.exit(1)

    _step(3, "Data-quality checks + star-schema load")
    engine = get_engine(engine_url)
    print(f"  database: {engine.dialect.name}")
    sales = pd.read_csv(SALES_SAMPLE, dtype={"invoice_no": str, "stock_code": str})
    visits = pd.read_csv(VISIT_LOG)
    primary = pd.read_csv(PRIMARY_SHIPMENTS, dtype={"sku_id": str})
    dq = load.load_all(setup, sales, visits, primary, engine)
    print(f"  rows in {dq['rows_in']:,} | loaded {dq['rows_loaded']:,} | quarantined {dq['rows_quarantined']:,}")
    for reason, n in dq["quarantine_by_reason"].items():
        print(f"    - {reason:<24}{n:>7,}")

    _step(4, "Distribution KPIs (sql/kpis/*.sql)")
    results = kpis.run_kpis(engine, OUTPUT_DIR / "kpis")
    s = results["kpi_summary"].iloc[0]
    print(
        f"  outlet coverage {s.outlet_coverage:.1%} | strike rate {s.strike_rate:.1%} | "
        f"beat compliance {s.beat_compliance:.1%} | lines/call {s.lines_per_call:.2f}"
    )
    top = results["distributor_scorecard"].iloc[0]
    print(f"  #1 distributor: {top.distributor_name} (£{top.revenue:,.0f})")

    _step(5, f"Beat-route optimisation (OR-Tools, {time_limit_s:.1f}s per beat)")
    route_summary, route_stops = routing.optimise_all_beats(setup, time_limit_s)
    route_summary.to_sql("route_summary", engine, if_exists="replace", index=False)
    route_stops.to_sql("route_stops", engine, if_exists="replace", index=False)
    route_summary.to_csv(OUTPUT_DIR / "route_summary.csv", index=False)
    # How often each beat ran in the period = number of planned visit dates for that beat.
    runs = visits.groupby("beat_id")["visit_date"].nunique()
    route_summary["runs_in_period"] = route_summary["beat_id"].map(runs).fillna(0)
    base_w, opt_w = route_summary["baseline_km"].sum(), route_summary["optimised_km"].sum()
    period_saving = float((route_summary["saving_km"] * route_summary["runs_in_period"]).sum())
    improved = int((route_summary["saving_km"] > 0.0005).sum())
    print(
        f"  weekly distance: as-listed {base_w:,.1f} km -> optimised {opt_w:,.1f} km "
        f"(saving {base_w - opt_w:,.1f} km, {(base_w - opt_w) / base_w:.1%})"
    )
    print(f"  beats improved: {improved}/{len(route_summary)} | saving over the period: {period_saving:,.0f} km")

    _step(6, "Charts + metrics.json")
    chart_paths = charts.make_charts(results, route_summary, ROOT / "docs" / "charts")
    for p in chart_paths:
        print(f"  chart: {p.relative_to(ROOT).as_posix()}")

    cov_m = results["coverage_monthly"]["outlet_coverage"]
    reps = results["rep_productivity"]
    sku = results["sku_performance"]
    metrics = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "database": engine.dialect.name,
        "period": setup["period"],
        "data": {
            "real_sales_source": "UCI Online Retail II (CC BY 4.0) - sample in data/sample/sales_sample.csv.gz",
            "synthetic_parts": [
                "territories",
                "distributors",
                "outlet names/GPS/channel",
                "reps",
                "beats",
                "visit log",
                "primary shipments",
            ],
        },
        "setup": {
            "territories": len(setup["territories"]),
            "distributors": len(setup["distributors"]),
            "outlets_universe": len(setup["outlets"]),
            "skus_in_master": len(setup["skus"]),
            "reps": len(setup["reps"]),
            "beats": len(setup["beats"]),
            "config_errors": len(report.errors),
            "config_warnings": len(report.warnings),
        },
        "data_quality": {
            "rows_in": dq["rows_in"],
            "rows_loaded": dq["rows_loaded"],
            "rows_quarantined": dq["rows_quarantined"],
            "quarantine_pct": round(dq["rows_quarantined"] / dq["rows_in"], 4),
            "quarantine_by_reason": dq["quarantine_by_reason"],
        },
        "kpis": {
            "total_revenue_gbp": round(float(s.total_revenue), 2),
            "invoices": int(s.invoices),
            "billed_outlets": int(s.billed_outlets),
            "outlet_coverage_period": round(float(s.outlet_coverage), 4),
            "outlet_coverage_monthly_avg": round(float(cov_m.mean()), 4),
            "sales_per_billed_outlet_gbp": round(float(s.sales_per_billed_outlet), 2),
            "active_skus": int(s.active_skus),
            "planned_visits": int(s.planned_visits),
            "actual_visits": int(s.actual_visits),
            "productive_visits": int(s.productive_visits),
            "beat_compliance": round(float(s.beat_compliance), 4),
            "strike_rate": round(float(s.strike_rate), 4),
            "visit_conversion": round(float(s.visit_conversion), 4),
            "lines_per_call": round(float(s.lines_per_call), 2),
            "strike_rate_best_rep": round(float(reps["strike_rate"].max()), 4),
            "strike_rate_worst_rep": round(float(reps["strike_rate"].min()), 4),
            "median_sku_sell_through": round(float(sku["sell_through"].median()), 4),
            "top_distributor": str(top.distributor_name),
            "top_distributor_revenue_gbp": round(float(top.revenue), 2),
        },
        "routing": {
            "beats_optimised": len(route_summary),
            "beats_improved": improved,
            "solver": f"OR-Tools RoutingModel, PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH, {time_limit_s}s/beat",
            "distance_type": "haversine straight-line km (depot -> outlets -> depot)",
            "weekly_baseline_km": round(float(base_w), 1),
            "weekly_optimised_km": round(float(opt_w), 1),
            "weekly_saving_km": round(float(base_w - opt_w), 1),
            "saving_pct": round(float((base_w - opt_w) / base_w), 4),
            "period_saving_km": round(period_saving, 0),
            "max_beat_saving_pct": round(float(route_summary["saving_pct"].max()), 4),
        },
        "runtime_seconds": round(time.time() - t0, 1),
    }
    METRICS_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"  wrote {METRICS_FILE.name} ({metrics['runtime_seconds']}s total)")
    return metrics


def main() -> None:
    p = argparse.ArgumentParser(description="ShelfReach pipeline")
    p.add_argument("--rebuild-sample", action="store_true", help="re-download and re-cut the real sample")
    p.add_argument("--regenerate", action="store_true", help="regenerate the SYNTHETIC distribution layer")
    p.add_argument("--time-limit", type=float, default=1.0, help="OR-Tools seconds per beat")
    args = p.parse_args()
    run(args.rebuild_sample, args.regenerate, args.time_limit)


if __name__ == "__main__":
    main()
