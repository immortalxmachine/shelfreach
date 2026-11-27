"""KPI SQL checked against the hand-calculated fixture (see conftest.py)."""

import pytest

from shelfreach.db import read_sql
from shelfreach.kpis import kpi_files, run_kpis


def test_dq_quarantines_bad_rows_with_reasons(loaded):
    _, stats = loaded
    assert stats["rows_in"] == 7
    assert stats["rows_loaded"] == 3
    assert stats["quarantine_by_reason"] == {
        "cancellation_invoice": 1,
        "missing_customer_id": 1,
        "sku_not_in_master": 1,
        "duplicate_row": 1,
    }


def test_headline_kpis(loaded):
    engine, _ = loaded
    s = run_kpis(engine)["kpi_summary"].iloc[0]
    assert s.total_revenue == pytest.approx(10 * 2 + 5 * 3 + 4 * 2)  # 43.0
    assert s.universe_outlets == 3
    assert s.billed_outlets == 2
    assert s.outlet_coverage == pytest.approx(2 / 3)
    assert s.planned_visits == 6
    assert s.actual_visits == 4
    assert s.productive_visits == 2
    assert s.beat_compliance == pytest.approx(4 / 6)
    assert s.strike_rate == pytest.approx(2 / 6)
    assert s.lines_per_call == pytest.approx(1.5)
    assert s.sales_per_billed_outlet == pytest.approx(43 / 2)


def test_sku_distribution_and_sell_through(loaded):
    engine, _ = loaded
    sku = run_kpis(engine)["sku_performance"].set_index("sku_id")
    # A1: bought by O1 and O2 -> 2/3 numeric; those outlets hold 100% of sales -> weighted 1.0
    assert sku.loc["A1", "numeric_distribution"] == pytest.approx(2 / 3)
    assert sku.loc["A1", "weighted_distribution"] == pytest.approx(1.0)
    # B2: only O1 (35 of 43 revenue)
    assert sku.loc["B2", "numeric_distribution"] == pytest.approx(1 / 3)
    assert sku.loc["B2", "weighted_distribution"] == pytest.approx(35 / 43)
    assert sku.loc["A1", "sell_through"] == pytest.approx(14 / 20)
    assert sku.loc["A1", "revenue_rank"] == 1


def test_distributor_rank_and_mom_lag(loaded):
    engine, _ = loaded
    k = run_kpis(engine)
    assert k["distributor_scorecard"].iloc[0]["revenue_rank"] == 1
    mom = k["distributor_mom_growth"]
    assert len(mom) == 1  # one month in the fixture
    assert mom.iloc[0]["prev_revenue"] is None or mom["prev_revenue"].isna().all()


def test_beat_compliance_per_beat(loaded):
    engine, _ = loaded
    b = read_sql("SELECT * FROM fact_visits", engine)
    assert len(b) == 6
    beats = run_kpis(engine)["beat_compliance"]
    assert beats.iloc[0]["missed_visits"] == 2
    assert beats.iloc[0]["beat_compliance"] == pytest.approx(4 / 6)


def test_every_kpi_file_runs(loaded):
    engine, _ = loaded
    results = run_kpis(engine)
    assert len(results) == len(kpi_files())
