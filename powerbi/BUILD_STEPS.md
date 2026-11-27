# Building the ShelfReach Power BI report

> **Status: pending.** The `.pbix` file and its screenshot have to be made by hand in Power BI Desktop, which only runs on Windows. Do not add a mock-up in their place.
> When it is done, save `powerbi/ShelfReach.pbix` and `docs/screenshots/08-powerbi.png`, then remove the "pending" note from the README.

## 1. Produce the data

```bash
python -m shelfreach.pipeline          # fills data/shelfreach.db (SQLite) and outputs/kpis/*.csv
```

Power BI Desktop cannot read SQLite without an ODBC driver. Pick one of these:

- **Easiest: CSV export.** Run the snippet below to write every table to `outputs/powerbi/*.csv`:
  ```bash
  python -c "import pandas as pd; from shelfreach.db import get_engine; e=get_engine(); import pathlib; p=pathlib.Path('outputs/powerbi'); p.mkdir(parents=True, exist_ok=True); [pd.read_sql(f'SELECT * FROM {t}', e).to_csv(p/f'{t}.csv', index=False) for t in ['fact_sales','fact_visits','fact_primary','dim_territory','dim_distributor','dim_outlet','dim_sku','dim_rep','dim_beat','bridge_beat_outlet','dim_date','route_summary','dq_quarantine']]"
  ```
- **Postgres:** run `docker compose up`, then use *Get data → PostgreSQL*, server `localhost:5470`, database `shelfreach`.

## 2. Load and model

1. *Get data → Text/CSV* (or PostgreSQL), and load all the tables above.
2. In *Model view*, create these relationships (single direction, many-to-one):
   - `dim_distributor[territory_id]` → `dim_territory[territory_id]`
   - `dim_outlet[distributor_id]` → `dim_distributor[distributor_id]`
   - `fact_sales[outlet_id]` → `dim_outlet[outlet_id]`
   - `fact_sales[sku_id]` → `dim_sku[sku_id]`
   - `fact_sales[invoice_date]` → `dim_date[date_key]`
   - `fact_visits[outlet_id]` → `dim_outlet[outlet_id]`
   - `fact_visits[rep_id]` → `dim_rep[rep_id]`
   - `fact_visits[visit_date]` → `dim_date[date_key]`
   - `fact_primary[sku_id]` → `dim_sku[sku_id]`
   - `dim_rep[distributor_id]` → `dim_distributor[distributor_id]` (mark it inactive if Power BI reports ambiguity)
3. Set the data types: the `*_date` and `date_key` columns as **Text** (or convert both sides to Date), money columns as Decimal, and the visit flags as Whole number.
4. Add every measure from [`DAX_measures.md`](DAX_measures.md). Put them in a `_Measures` table.

## 3. Report pages (the same as the Streamlit pages)

| Page | Visuals |
|---|---|
| Territory overview | KPI cards (Revenue, Outlet Coverage %, Strike Rate %, Beat Compliance %, Lines per Call); clustered bar of Revenue by territory; line of Outlet Coverage % by `year_month` |
| Distributor scorecard | Table: distributor, territory, Revenue, Distributor Revenue Rank, Outlet Coverage %, Sales per Billed Outlet, Strike Rate %; line of Revenue by month with MoM Growth % in the tooltip |
| SKU performance | Table of top SKUs (Revenue, Numeric Distribution %, Weighted Distribution %, Velocity, Sell-Through %); slicer on `dim_sku[category]` |
| Beat compliance | Matrix rep × weekday with Beat Compliance % (conditional formatting); bar of Missed Visits by beat |
| Route saving | Cards: Baseline km, Optimised km, Route Saving %; bar of saving by rep |

Add a text box on each page that says: *Sales lines REAL (UCI Online Retail II, CC BY 4.0); distribution layer SYNTHETIC.*

## 4. Check the numbers

The Territory overview cards must match `metrics.json → kpis`: outlet coverage 80.0%, strike rate 13.0%, beat compliance 82.2%, lines per call 24.32. If they do not, check the relationships before changing the measures.

## 5. Save and screenshot

- Save as `powerbi/ShelfReach.pbix`.
- Take a screenshot of the Territory overview page and save it as `docs/screenshots/08-powerbi.png`, at no more than 1 MB.
