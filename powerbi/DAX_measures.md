# DAX measures for the ShelfReach Power BI model

These measures use the star-schema tables the pipeline writes (`fact_sales`, `fact_visits`, `fact_primary`, `dim_*`, `bridge_beat_outlet`, `route_summary`). Each one gives the same result as the matching SQL file in `sql/kpis/`, so the Power BI numbers can be checked against `metrics.json`.

## Base measures

```DAX
Revenue = SUM ( fact_sales[net_amount] )

Units = SUM ( fact_sales[quantity] )

Invoices = DISTINCTCOUNT ( fact_sales[invoice_no] )

Universe Outlets = COUNTROWS ( dim_outlet )

Billed Outlets = DISTINCTCOUNT ( fact_sales[outlet_id] )
```

## Distribution KPIs

```DAX
-- Outlet coverage = outlets billed / outlets in the universe (sql/kpis/02_coverage_by_territory.sql)
Outlet Coverage % =
DIVIDE ( [Billed Outlets], CALCULATE ( [Universe Outlets], REMOVEFILTERS ( fact_sales ) ) )

Sales per Billed Outlet = DIVIDE ( [Revenue], [Billed Outlets] )

-- Numeric distribution of the SKU(s) in filter context
Numeric Distribution % =
DIVIDE ( [Billed Outlets], CALCULATE ( [Universe Outlets], REMOVEFILTERS ( dim_sku ) ) )

-- Weighted distribution: sales of ALL SKUs in the outlets that bought the selected SKU / total sales
Weighted Distribution % =
VAR StockingOutlets = VALUES ( fact_sales[outlet_id] )
VAR StockedRevenue =
    CALCULATE ( [Revenue], REMOVEFILTERS ( dim_sku ), TREATAS ( StockingOutlets, fact_sales[outlet_id] ) )
VAR TotalRevenue = CALCULATE ( [Revenue], REMOVEFILTERS ( dim_sku ) )
RETURN DIVIDE ( StockedRevenue, TotalRevenue )

-- Sell-through uses SYNTHETIC primary shipments
Units Shipped = SUM ( fact_primary[units_shipped] )
Sell-Through % = DIVIDE ( [Units], [Units Shipped] )

Weeks in Period = DISTINCTCOUNT ( dim_date[week_key] )
Velocity (units/outlet/week) = DIVIDE ( DIVIDE ( [Units], [Billed Outlets] ), [Weeks in Period] )
```

## Visit KPIs (SYNTHETIC visit log joined to REAL billing weeks)

Add a calculated column to `fact_visits` once, so that "productive" is decided per row:

```DAX
-- Calculated column on fact_visits
Productive =
VAR o = fact_visits[outlet_id]
VAR w = fact_visits[week_key]
VAR billed =
    NOT ISEMPTY ( FILTER ( fact_sales, fact_sales[outlet_id] = o && fact_sales[week_key] = w ) )
RETURN IF ( fact_visits[visited] = 1 && billed, 1, 0 )

-- Calculated column: distinct SKUs billed that week (0 if not productive)
Lines =
VAR o = fact_visits[outlet_id]
VAR w = fact_visits[week_key]
RETURN IF ( fact_visits[Productive] = 1,
    CALCULATE ( DISTINCTCOUNT ( fact_sales[sku_id] ), fact_sales[outlet_id] = o, fact_sales[week_key] = w, REMOVEFILTERS ( fact_visits ) ),
    0 )
```

```DAX
Planned Visits = COUNTROWS ( fact_visits )
Actual Visits = SUM ( fact_visits[visited] )
Productive Visits = SUM ( fact_visits[Productive] )

Beat Compliance % = DIVIDE ( [Actual Visits], [Planned Visits] )
Strike Rate % = DIVIDE ( [Productive Visits], [Planned Visits] )
Lines per Call = DIVIDE ( SUM ( fact_visits[Lines] ), [Productive Visits] )
Missed Visits = [Planned Visits] - [Actual Visits]
```

## Ranking and growth (the DAX versions of RANK() and LAG())

```DAX
Distributor Revenue Rank =
RANKX ( ALL ( dim_distributor ), [Revenue], , DESC, Dense )

Revenue Previous Month =
VAR m = SELECTEDVALUE ( dim_date[year_month] )
VAR prev =
    CALCULATE ( MAX ( dim_date[year_month] ), REMOVEFILTERS ( dim_date ), dim_date[year_month] < m )
RETURN CALCULATE ( [Revenue], REMOVEFILTERS ( dim_date ), dim_date[year_month] = prev )

MoM Growth % = DIVIDE ( [Revenue] - [Revenue Previous Month], [Revenue Previous Month] )
```

## Route optimisation

```DAX
Baseline km = SUM ( route_summary[baseline_km] )
Optimised km = SUM ( route_summary[optimised_km] )
Route Saving % = DIVIDE ( [Baseline km] - [Optimised km], [Baseline km] )
```
