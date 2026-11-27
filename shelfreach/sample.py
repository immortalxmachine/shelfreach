"""Cut a small, committed sample from the REAL UCI Online Retail II data.

What we keep (seeded, so the sample is reproducible):
  * UK rows only (the synthetic territories are UK cities)
  * analysis window from config/account.yaml (2011-03-01 .. 2011-11-30)
  * a random sample of customers with >= 4 invoices -> these become "outlets"
  * ALL of their lines, including cancellations / bad rows (the DQ step needs them)
  * a small random slice of rows with no Customer ID (to exercise quarantine)

Usage:  python -m shelfreach.sample      (needs data_download first)
"""

import pandas as pd

from shelfreach.config import load_yaml
from shelfreach.paths import RAW_XLSX, SALES_SAMPLE


def build_sample(n_customers: int = 480, null_customer_frac: float = 0.01, seed: int = 42) -> pd.DataFrame:
    account = load_yaml("account.yaml")
    start, end = account["period"]["start"], account["period"]["end"]

    # The 2010-2011 sheet covers our analysis window; read StockCode/Invoice as text.
    df = pd.read_excel(RAW_XLSX, sheet_name="Year 2010-2011", dtype={"Invoice": str, "StockCode": str})
    df = df[df["Country"] == "United Kingdom"]
    df = df[(df["InvoiceDate"] >= start) & (df["InvoiceDate"] < pd.Timestamp(end) + pd.Timedelta(days=1))]

    # Customers with enough activity to look like a regular outlet.
    with_id = df[df["Customer ID"].notna()]
    invoices = with_id.groupby("Customer ID")["Invoice"].nunique()
    eligible = invoices[invoices >= 4].index.to_series()
    chosen = eligible.sample(n=n_customers, random_state=seed)

    kept = with_id[with_id["Customer ID"].isin(chosen)]
    no_id = df[df["Customer ID"].isna()].sample(frac=null_customer_frac, random_state=seed)
    out = pd.concat([kept, no_id]).sort_values(["InvoiceDate", "Invoice"])

    # Tidy column names; Customer ID becomes a nullable integer string.
    out = out.rename(
        columns={
            "Invoice": "invoice_no",
            "StockCode": "stock_code",
            "Description": "description",
            "Quantity": "quantity",
            "InvoiceDate": "invoice_ts",
            "Price": "unit_price",
            "Customer ID": "customer_id",
        }
    ).drop(columns=["Country"])
    out["customer_id"] = out["customer_id"].astype("Int64")
    SALES_SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(SALES_SAMPLE, index=False)
    print(f"Wrote {len(out):,} real rows ({out['customer_id'].nunique()} customers) -> {SALES_SAMPLE}")
    return out


if __name__ == "__main__":
    build_sample()
