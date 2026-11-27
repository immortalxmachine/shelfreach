"""Tiny hand-made fixture so every KPI can be checked against numbers we can
work out on paper.

Setup: 1 territory, 1 distributor, 3 outlets (O1, O2 bill; O3 is a prospect),
2 SKUs, 1 rep, 1 Monday beat. Period = two weeks (Mondays 7 and 14 March 2011).

Visits (6 planned):      week 1: O1 visited, O2 visited, O3 missed
                         week 2: O1 missed,  O2 visited, O3 visited      -> 4/6 visited
Sales:  O1 week 1: SKU A1 x10 @ 2.00, SKU B2 x5 @ 3.00  (2 lines)
        O2 week 2: SKU A1 x4 @ 2.00                     (1 line)
Productive = visited AND billed that week: O1 wk1, O2 wk2 -> 2/6 strike rate
Lines per call = (2 + 1) / 2 = 1.5;  coverage = 2 billed / 3 outlets.
Plus 4 bad rows that DQ must quarantine.
"""

import os

import pandas as pd
import pytest

from shelfreach.db import get_engine


def make_setup() -> dict:
    return {
        "period": {"start": "2011-03-07", "end": "2011-03-20"},
        "working_days": [0, 1, 2, 3, 4, 5],
        "non_product_codes": ["POST"],
        "dq": {"max_unit_price": 1000, "max_quantity": 5000},
        "territories": [{"territory_id": "T1", "name": "Test Town"}],
        "distributors": [
            {"distributor_id": "D1", "name": "Test Dist", "territory_id": "T1", "depot_lat": 51.50, "depot_lon": -0.10}
        ],
        "outlets": [
            {
                "outlet_id": "O1",
                "name": "Alpha Store",
                "customer_id": 101,
                "distributor_id": "D1",
                "channel": "General Trade",
                "lat": 51.51,
                "lon": -0.11,
            },
            {
                "outlet_id": "O2",
                "name": "Beta Store",
                "customer_id": 102,
                "distributor_id": "D1",
                "channel": "General Trade",
                "lat": 51.52,
                "lon": -0.09,
            },
            {
                "outlet_id": "O3",
                "name": "Gamma Store",
                "customer_id": None,
                "distributor_id": "D1",
                "channel": "Convenience",
                "lat": 51.49,
                "lon": -0.12,
            },
        ],
        "categories": ["Kitchen", "Decor"],
        "skus": [
            {"sku_id": "A1", "name": "MUG", "category": "Kitchen", "list_price": 2.0},
            {"sku_id": "B2", "name": "SIGN", "category": "Decor", "list_price": 3.0},
        ],
        "reps": [{"rep_id": "R1", "name": "Test Rep", "distributor_id": "D1"}],
        "beats": [{"beat_id": "R1-MON", "rep_id": "R1", "weekday": 0, "outlets": ["O1", "O2", "O3"]}],
    }


def make_sales() -> pd.DataFrame:
    rows = [
        # good rows
        ("1001", "A1", "MUG", 10, "2011-03-08 10:00:00", 2.0, 101),
        ("1001", "B2", "SIGN", 5, "2011-03-08 10:00:00", 3.0, 101),
        ("1002", "A1", "MUG", 4, "2011-03-16 09:00:00", 2.0, 102),
        # bad rows
        ("C1003", "A1", "MUG", -2, "2011-03-09 10:00:00", 2.0, 101),  # cancellation
        ("1004", "A1", "MUG", 1, "2011-03-09 10:00:00", 2.0, None),  # missing customer
        ("1005", "ZZ9", "UNKNOWN", 1, "2011-03-09 10:00:00", 2.0, 101),  # SKU not in master
        ("1001", "A1", "MUG", 10, "2011-03-08 10:00:00", 2.0, 101),  # exact duplicate
    ]
    df = pd.DataFrame(
        rows, columns=["invoice_no", "stock_code", "description", "quantity", "invoice_ts", "unit_price", "customer_id"]
    )
    df["customer_id"] = df["customer_id"].astype("Int64")
    return df


def make_visits() -> pd.DataFrame:
    rows = [
        ("2011-03-07", "R1", "R1-MON", "O1", 1, 1),
        ("2011-03-07", "R1", "R1-MON", "O2", 2, 1),
        ("2011-03-07", "R1", "R1-MON", "O3", 3, 0),
        ("2011-03-14", "R1", "R1-MON", "O1", 1, 0),
        ("2011-03-14", "R1", "R1-MON", "O2", 2, 1),
        ("2011-03-14", "R1", "R1-MON", "O3", 3, 1),
    ]
    return pd.DataFrame(rows, columns=["visit_date", "rep_id", "beat_id", "outlet_id", "planned_seq", "visited"])


def make_primary() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "distributor_id": ["D1", "D1"],
            "sku_id": ["A1", "B2"],
            "year_month": ["2011-03", "2011-03"],
            "units_shipped": [20, 10],
        }
    )


@pytest.fixture
def setup_dict() -> dict:
    return make_setup()


@pytest.fixture
def engine(tmp_path):
    """SQLite file per test by default; CI sets TEST_DATABASE_URL to run the same tests on Postgres."""
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    return get_engine(url)


@pytest.fixture
def loaded(engine):
    from shelfreach.load import load_all

    stats = load_all(make_setup(), make_sales(), make_visits(), make_primary(), engine)
    return engine, stats
