"""ShelfReach manager reports (Streamlit).

Pages = the standard reports a CS team sets up for a brand manager:
    Territory overview | Distributor scorecard | SKU performance | Beat compliance | Route map

Run:  python -m shelfreach.pipeline   (once, to fill the database)
      streamlit run app/streamlit_app.py --server.port 8570
"""

import sys
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make 'shelfreach' importable

from shelfreach.db import get_engine, read_sql  # noqa: E402
from shelfreach.kpis import run_kpis  # noqa: E402
from shelfreach.paths import METRICS_FILE  # noqa: E402

st.set_page_config(page_title="ShelfReach", page_icon="🛒", layout="wide")
SYNTHETIC_NOTE = (
    "Sales lines are REAL (UCI Online Retail II, CC BY 4.0). Territories, distributors, outlet locations, "
    "reps, beats, visit logs and primary shipments are SYNTHETIC (seeded generator)."
)
LABEL_CSS = "'font-size:10px;font-weight:bold;color:#fff;margin:-6px 0 0 -3px'"
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


@st.cache_data
def load_reports() -> dict[str, pd.DataFrame]:
    """Run the KPI SQL once and cache the results for the session."""
    engine = get_engine()
    out = run_kpis(engine)
    for table in ("route_summary", "route_stops", "dim_outlet", "dim_distributor", "dim_rep", "dim_territory"):
        out[table] = read_sql(f"SELECT * FROM {table}", engine)
    return out


def pct(x: float) -> str:
    return f"{x:.1%}"


try:
    R = load_reports()
except Exception as exc:  # database empty or missing
    st.error(f"No data yet - run `python -m shelfreach.pipeline` first. ({exc})")
    st.stop()

st.sidebar.title("ShelfReach")
st.sidebar.caption("FMCG retail-distribution reports")
page = st.sidebar.radio(
    "Report",
    ["Territory overview", "Distributor scorecard", "SKU performance", "Beat compliance", "Route map"],
)
st.sidebar.info(SYNTHETIC_NOTE)
if METRICS_FILE.exists():
    st.sidebar.caption("Numbers come from the last pipeline run (metrics.json).")

summary = R["kpi_summary"].iloc[0]

# ---------------------------------------------------------------- Territory overview
if page == "Territory overview":
    st.title("Territory overview")
    c = st.columns(5)
    c[0].metric("Secondary sales", f"£{summary.total_revenue:,.0f}")
    c[1].metric("Outlet coverage", pct(summary.outlet_coverage), help="Outlets billed / outlets in universe")
    c[2].metric("Strike rate", pct(summary.strike_rate), help="Productive visits / planned visits")
    c[3].metric("Beat compliance", pct(summary.beat_compliance), help="Visited / planned")
    c[4].metric("Lines per call", f"{summary.lines_per_call:.1f}", help="Distinct SKUs per productive visit")

    terr = R["coverage_by_territory"].copy()
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Coverage and sales by territory")
        show = terr[
            [
                "territory_name",
                "universe_outlets",
                "billed_outlets",
                "outlet_coverage",
                "revenue",
                "sales_per_billed_outlet",
            ]
        ]
        st.dataframe(
            show.style.format(
                {"outlet_coverage": "{:.1%}", "revenue": "£{:,.0f}", "sales_per_billed_outlet": "£{:,.0f}"}
            ),
            hide_index=True,
            width="stretch",
        )
        st.subheader("Monthly outlet coverage")
        cov = R["coverage_monthly"].set_index("year_month")[["outlet_coverage"]] * 100
        st.line_chart(cov, y_label="% of outlet universe billed")
    with right:
        st.subheader("Revenue by territory")
        st.bar_chart(terr.set_index("territory_name")["revenue"], y_label="£")
        st.subheader("Category mix")
        cat = R["category_performance"][["category", "revenue_share"]].set_index("category") * 100
        st.bar_chart(cat, horizontal=True, x_label="% of revenue")

# ---------------------------------------------------------------- Distributor scorecard
elif page == "Distributor scorecard":
    st.title("Distributor scorecard")
    sc = R["distributor_scorecard"]
    st.dataframe(
        sc[
            [
                "revenue_rank",
                "distributor_name",
                "territory_name",
                "rank_in_territory",
                "revenue",
                "billed_outlets",
                "outlet_coverage",
                "sales_per_billed_outlet",
                "lines_per_invoice",
                "beat_compliance",
                "strike_rate",
            ]
        ].style.format(
            {
                "revenue": "£{:,.0f}",
                "outlet_coverage": "{:.1%}",
                "sales_per_billed_outlet": "£{:,.0f}",
                "lines_per_invoice": "{:.1f}",
                "beat_compliance": "{:.1%}",
                "strike_rate": "{:.1%}",
            }
        ),
        hide_index=True,
        width="stretch",
    )
    st.subheader("Month-over-month revenue growth (LAG)")
    mom = R["distributor_mom_growth"].merge(sc[["distributor_id", "distributor_name"]], on="distributor_id")
    pivot = mom.pivot(index="year_month", columns="distributor_name", values="revenue")
    st.line_chart(pivot, y_label="£ revenue")
    growth = mom.pivot(index="distributor_name", columns="year_month", values="mom_growth")
    st.dataframe(growth.style.format("{:+.1%}", na_rep="-"), width="stretch")

# ---------------------------------------------------------------- SKU performance
elif page == "SKU performance":
    st.title("SKU performance")
    sku = R["sku_performance"]
    cats = ["All"] + sorted(sku["category"].unique())
    choice = st.selectbox("Category", cats)
    view = sku if choice == "All" else sku[sku["category"] == choice]
    st.caption(
        "Sell-through uses SYNTHETIC primary shipments; numeric/weighted distribution and velocity use REAL sales."
    )
    st.dataframe(
        view.head(50)[
            [
                "revenue_rank",
                "sku_id",
                "sku_name",
                "category",
                "units",
                "revenue",
                "numeric_distribution",
                "weighted_distribution",
                "velocity_units_per_outlet_week",
                "sell_through",
            ]
        ].style.format(
            {
                "revenue": "£{:,.0f}",
                "numeric_distribution": "{:.1%}",
                "weighted_distribution": "{:.1%}",
                "velocity_units_per_outlet_week": "{:.2f}",
                "sell_through": "{:.1%}",
            }
        ),
        hide_index=True,
        width="stretch",
    )
    st.subheader("Numeric vs weighted distribution (top 200 SKUs)")
    st.scatter_chart(view.head(200), x="numeric_distribution", y="weighted_distribution", size="revenue")

# ---------------------------------------------------------------- Beat compliance
elif page == "Beat compliance":
    st.title("Beat compliance")
    reps = R["rep_productivity"]
    st.subheader("Rep productivity")
    st.dataframe(
        reps[
            [
                "strike_rate_rank",
                "rep_id",
                "rep_name",
                "distributor_id",
                "planned_visits",
                "actual_visits",
                "productive_visits",
                "beat_compliance",
                "strike_rate",
                "lines_per_call",
            ]
        ].style.format({"beat_compliance": "{:.1%}", "strike_rate": "{:.1%}", "lines_per_call": "{:.1f}"}),
        hide_index=True,
        width="stretch",
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Compliance and strike rate by month")
        m = R["visits_monthly"].set_index("year_month")[["beat_compliance", "strike_rate"]] * 100
        st.line_chart(m, y_label="% of planned visits")
    with right:
        st.subheader("Lowest-compliance beats (escalate)")
        b = R["beat_compliance"].copy()
        b["day"] = b["weekday"].map(lambda d: WEEKDAYS[int(d)])
        st.dataframe(
            b.head(10)[["beat_id", "rep_id", "day", "planned_visits", "missed_visits", "beat_compliance"]].style.format(
                {"beat_compliance": "{:.1%}"}
            ),
            hide_index=True,
            width="stretch",
        )

# ---------------------------------------------------------------- Route map
else:
    st.title("Beat route: as-listed vs optimised")
    rs = R["route_summary"]
    tot_b, tot_o = rs["baseline_km"].sum(), rs["optimised_km"].sum()
    c = st.columns(3)
    c[0].metric("Weekly km, as-listed order", f"{tot_b:,.0f}")
    c[1].metric("Weekly km, OR-Tools order", f"{tot_o:,.0f}")
    c[2].metric(
        "Saving", f"{(tot_b - tot_o) / tot_b:.1%}", delta=f"-{tot_b - tot_o:,.0f} km/week", delta_color="inverse"
    )
    beats = rs.sort_values("saving_km", ascending=False)["beat_id"].tolist()
    beat = st.selectbox("Beat (rep-day)", beats, index=0)
    row = rs[rs["beat_id"] == beat].iloc[0]
    st.caption(
        f"{beat}: {int(row.n_outlets)} outlets | as-listed {row.baseline_km:.1f} km -> optimised "
        f"{row.optimised_km:.1f} km ({row.saving_pct:.1%} shorter). Straight-line distances; SYNTHETIC outlet GPS."
    )
    stops = R["route_stops"][R["route_stops"]["beat_id"] == beat]
    names = R["dim_outlet"].set_index("outlet_id")["outlet_name"].to_dict()
    cols = st.columns(2)
    for col, version, colour, title in (
        (cols[0], "baseline", "#eb6834", "As-listed (alphabetical) order"),
        (cols[1], "optimised", "#2a78d6", "OR-Tools optimised order"),
    ):
        s = stops[stops["version"] == version].sort_values("seq")
        fmap = folium.Map(location=[s["lat"].mean(), s["lon"].mean()], tiles="OpenStreetMap")
        fmap.fit_bounds([[s["lat"].min(), s["lon"].min()], [s["lat"].max(), s["lon"].max()]])
        folium.PolyLine(s[["lat", "lon"]].values.tolist(), color=colour, weight=3).add_to(fmap)
        for _, p in s.iterrows():
            if p.outlet_id == "DEPOT":
                folium.Marker([p.lat, p.lon], tooltip="Distributor depot", icon=folium.Icon(color="gray")).add_to(fmap)
            else:
                folium.CircleMarker(
                    [p.lat, p.lon],
                    radius=7,
                    color=colour,
                    fill=True,
                    fill_opacity=0.9,
                    tooltip=f"#{p.seq} {names.get(p.outlet_id, p.outlet_id)}",
                ).add_to(fmap)
                folium.Marker(
                    [p.lat, p.lon],
                    icon=folium.DivIcon(html=f"<div style={LABEL_CSS}>{p.seq}</div>"),
                ).add_to(fmap)
        with col:
            st.subheader(title)
            st_folium(fmap, height=380, width=None, key=f"map-{version}-{beat}", returned_objects=[])
