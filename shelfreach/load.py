"""Data-quality checks, quarantine, and the star-schema load.

Star schema (one fact per business event, dimensions describe the who/what/where):

    dim_territory -< dim_distributor -< dim_outlet >- bridge_beat_outlet -< dim_beat >- dim_rep
                                          |
    dim_sku ----------------------- fact_sales (REAL secondary sales lines)
    dim_date                        fact_visits (SYNTHETIC planned / visited calls)
                                    fact_primary (SYNTHETIC distributor stock receipts)
    dq_quarantine  (rejected sales lines + the reason they were rejected)
"""

import pandas as pd
from sqlalchemy.engine import Engine

from shelfreach.synth import week_key

# Rules run in this order; a row is quarantined with the FIRST rule it fails.
DQ_RULES = [
    "missing_customer_id",
    "cancellation_invoice",
    "non_positive_quantity",
    "non_positive_price",
    "non_product_code",
    "price_outlier",
    "quantity_outlier",
    "unknown_outlet",
    "sku_not_in_master",
    "outside_period",
    "duplicate_row",
]


def apply_dq(sales: pd.DataFrame, setup: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split raw sales into (clean, quarantine). Quarantine keeps every column + a 'reason'."""
    s = sales.copy().reset_index(drop=True)
    s["source_row"] = s.index + 1  # row number in the sample file (1-based) for traceability
    s["stock_code"] = s["stock_code"].astype(str).str.upper().str.strip()
    s["invoice_no"] = s["invoice_no"].astype(str)
    s["invoice_ts"] = pd.to_datetime(s["invoice_ts"])

    known_outlets = {o["customer_id"] for o in setup["outlets"] if o.get("customer_id") is not None}
    known_skus = {k["sku_id"] for k in setup["skus"]}
    dq = setup["dq"]
    start = pd.Timestamp(setup["period"]["start"])
    end = pd.Timestamp(setup["period"]["end"]) + pd.Timedelta(days=1)

    # Each rule is a boolean Series: True = the row FAILS the rule.
    checks = {
        "missing_customer_id": s["customer_id"].isna(),
        "cancellation_invoice": s["invoice_no"].str.startswith("C"),
        "non_positive_quantity": s["quantity"] <= 0,
        "non_positive_price": s["unit_price"] <= 0,
        "non_product_code": s["stock_code"].isin(setup["non_product_codes"]),
        "price_outlier": s["unit_price"] > dq["max_unit_price"],
        "quantity_outlier": s["quantity"] > dq["max_quantity"],
        "unknown_outlet": ~s["customer_id"].isin(known_outlets),
        "sku_not_in_master": ~s["stock_code"].isin(known_skus),
        "outside_period": (s["invoice_ts"] < start) | (s["invoice_ts"] >= end),
        # Exact repeat of an earlier line (same invoice, item, qty, price, time, customer).
        "duplicate_row": s.duplicated(
            subset=["invoice_no", "stock_code", "quantity", "unit_price", "invoice_ts", "customer_id"], keep="first"
        ),
    }
    s["reason"] = None
    for rule in DQ_RULES:  # first failing rule wins
        s.loc[s["reason"].isna() & checks[rule], "reason"] = rule

    quarantine = s[s["reason"].notna()].copy()
    quarantine["invoice_ts"] = quarantine["invoice_ts"].dt.strftime("%Y-%m-%d %H:%M:%S")
    clean = s[s["reason"].isna()].drop(columns=["reason"])
    return clean, quarantine


def build_fact_sales(clean: pd.DataFrame, setup: dict) -> pd.DataFrame:
    """Map customers to outlets and add portable date keys."""
    cust_to_outlet = {o["customer_id"]: o["outlet_id"] for o in setup["outlets"] if o.get("customer_id") is not None}
    f = pd.DataFrame(
        {
            "sales_line_id": clean["source_row"].astype(int),
            "invoice_no": clean["invoice_no"],
            "invoice_date": clean["invoice_ts"].dt.strftime("%Y-%m-%d"),
            "week_key": week_key(clean["invoice_ts"]),
            "year_month": clean["invoice_ts"].dt.strftime("%Y-%m"),
            "outlet_id": clean["customer_id"].astype(int).map(cust_to_outlet),
            "sku_id": clean["stock_code"],
            "quantity": clean["quantity"].astype(int),
            "unit_price": clean["unit_price"].astype(float),
        }
    )
    f["net_amount"] = (f["quantity"] * f["unit_price"]).round(2)
    return f


def build_dimensions(setup: dict) -> dict[str, pd.DataFrame]:
    """Turn the YAML account setup into dimension tables."""
    beats = setup["beats"]
    bridge = pd.DataFrame(
        [(b["beat_id"], oid, i) for b in beats for i, oid in enumerate(b["outlets"], start=1)],
        columns=["beat_id", "outlet_id", "listed_seq"],
    )
    days = pd.date_range(setup["period"]["start"], setup["period"]["end"], freq="D")
    dim_date = pd.DataFrame(
        {
            "date_key": days.strftime("%Y-%m-%d"),
            "year_month": days.strftime("%Y-%m"),
            "weekday": days.day_of_week,
            "week_key": week_key(pd.Series(days)).values,
        }
    )
    return {
        "dim_territory": pd.DataFrame(setup["territories"]).rename(columns={"name": "territory_name"}),
        "dim_distributor": pd.DataFrame(setup["distributors"]).rename(columns={"name": "distributor_name"}),
        "dim_outlet": pd.DataFrame(setup["outlets"])
        .rename(columns={"name": "outlet_name"})
        .astype({"customer_id": "Int64"}),
        "dim_sku": pd.DataFrame(setup["skus"]).rename(columns={"name": "sku_name"}),
        "dim_rep": pd.DataFrame(setup["reps"]).rename(columns={"name": "rep_name"}),
        "dim_beat": pd.DataFrame([{k: b[k] for k in ("beat_id", "rep_id", "weekday")} for b in beats]),
        "bridge_beat_outlet": bridge,
        "dim_date": dim_date,
    }


def load_all(setup: dict, sales: pd.DataFrame, visits: pd.DataFrame, primary: pd.DataFrame, engine: Engine) -> dict:
    """Run DQ, build every table and write them to the database. Returns DQ stats."""
    clean, quarantine = apply_dq(sales, setup)
    tables = build_dimensions(setup)
    tables["fact_sales"] = build_fact_sales(clean, setup)
    v = visits.copy()
    v["week_key"] = week_key(v["visit_date"])
    v["year_month"] = v["visit_date"].str[:7]
    tables["fact_visits"] = v
    tables["fact_primary"] = primary.copy()
    tables["dq_quarantine"] = quarantine[
        ["source_row", "invoice_no", "stock_code", "customer_id", "quantity", "unit_price", "invoice_ts", "reason"]
    ]

    for name, df in tables.items():
        # if_exists="replace" drops and recreates, so the pipeline is safely re-runnable.
        df.to_sql(name, engine, if_exists="replace", index=False)

    return {
        "rows_in": int(len(sales)),
        "rows_loaded": int(len(clean)),
        "rows_quarantined": int(len(quarantine)),
        "quarantine_by_reason": {k: int(v) for k, v in quarantine["reason"].value_counts().items()},
        "table_rows": {name: int(len(df)) for name, df in tables.items()},
    }
