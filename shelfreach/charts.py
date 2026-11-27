"""KPI charts saved from code (PNG) for the README.

Simple matplotlib with a calm, consistent style: one axis per chart, thin
marks, recessive grid, text in ink colours (never the series colour).
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no window needed - we only save files
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, ORANGE = "#2a78d6", "#eb6834"  # categorical slots 1 and 2
SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"


def _style(ax, title: str, ylabel: str = "") -> None:
    ax.set_facecolor(SURFACE)
    ax.set_title(title, loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.set_ylabel(ylabel, color=MUTED)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)


def _save(fig, path: Path) -> None:
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def make_charts(kpis: dict[str, pd.DataFrame], routes: pd.DataFrame, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    # 1. Monthly strike rate and beat compliance (same 0-100% scale, one axis).
    m = kpis["visits_monthly"]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(m["year_month"], m["beat_compliance"] * 100, color=BLUE, linewidth=2, marker="o", markersize=5)
    ax.plot(m["year_month"], m["strike_rate"] * 100, color=ORANGE, linewidth=2, marker="o", markersize=5)
    ax.annotate(
        "Beat compliance",
        (m["year_month"].iloc[-1], m["beat_compliance"].iloc[-1] * 100),
        xytext=(6, 0),
        textcoords="offset points",
        color=INK,
        fontsize=9,
        va="center",
    )
    ax.annotate(
        "Strike rate",
        (m["year_month"].iloc[-1], m["strike_rate"].iloc[-1] * 100),
        xytext=(6, 0),
        textcoords="offset points",
        color=INK,
        fontsize=9,
        va="center",
    )
    ax.set_ylim(0, 100)
    _style(ax, "Beat compliance vs strike rate by month", "% of planned visits")
    _save(fig, out_dir / "kpi_visits_monthly.png")
    paths.append(out_dir / "kpi_visits_monthly.png")

    # 2. Distributor revenue ranking.
    d = kpis["distributor_scorecard"].sort_values("revenue")
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.barh(d["distributor_name"], d["revenue"] / 1000, color=BLUE, height=0.6)
    for y, v in enumerate(d["revenue"] / 1000):
        ax.text(v, y, f"  £{v:,.0f}k", va="center", color=INK, fontsize=8)
    _style(ax, "Distributor revenue ranking (secondary sales)", "")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.grid(axis="y", visible=False)
    _save(fig, out_dir / "kpi_distributor_revenue.png")
    paths.append(out_dir / "kpi_distributor_revenue.png")

    # 3. Route distance per rep: as-listed vs optimised (weekly km).
    r = routes.groupby("rep_id", as_index=False)[["baseline_km", "optimised_km"]].sum()
    x = range(len(r))
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.bar([i - 0.2 for i in x], r["baseline_km"], width=0.38, color=ORANGE, label="As-listed order")
    ax.bar([i + 0.2 for i in x], r["optimised_km"], width=0.38, color=BLUE, label="OR-Tools order")
    ax.set_xticks(list(x), r["rep_id"])
    ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    _style(ax, "Weekly beat distance per rep (straight-line km)", "km per week")
    _save(fig, out_dir / "kpi_route_saving.png")
    paths.append(out_dir / "kpi_route_saving.png")
    return paths
