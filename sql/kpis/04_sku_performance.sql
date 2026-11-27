-- SKU performance: units, revenue, numeric and weighted distribution, velocity, sell-through.
--   numeric distribution  = outlets that bought the SKU / outlet universe
--   weighted distribution = total sales of those outlets / total sales of all outlets
--                           (being stocked in the BIG outlets counts for more)
--   velocity              = units per selling outlet per week
--   sell-through          = secondary units (outlet sales, REAL) / primary units (distributor receipts, SYNTHETIC)
WITH sec AS (
    SELECT sku_id,
           SUM(quantity)             AS units,
           SUM(net_amount)           AS revenue,
           COUNT(DISTINCT outlet_id) AS outlets_selling
    FROM fact_sales
    GROUP BY sku_id
),
outlet_rev AS (
    SELECT outlet_id, SUM(net_amount) AS revenue FROM fact_sales GROUP BY outlet_id
),
sku_outlet AS (
    SELECT DISTINCT sku_id, outlet_id FROM fact_sales
),
weighted AS (
    SELECT so.sku_id, SUM(r.revenue) AS stocked_outlet_revenue
    FROM sku_outlet so
    JOIN outlet_rev r ON r.outlet_id = so.outlet_id
    GROUP BY so.sku_id
),
prim AS (
    SELECT sku_id, SUM(units_shipped) AS units_shipped FROM fact_primary GROUP BY sku_id
)
SELECT k.sku_id,
       k.sku_name,
       k.category,
       sec.units,
       sec.revenue,
       sec.outlets_selling,
       1.0 * sec.outlets_selling / NULLIF((SELECT COUNT(*) FROM dim_outlet), 0)             AS numeric_distribution,
       1.0 * w.stocked_outlet_revenue / NULLIF((SELECT SUM(net_amount) FROM fact_sales), 0) AS weighted_distribution,
       1.0 * sec.units / NULLIF(sec.outlets_selling, 0)
           / NULLIF((SELECT COUNT(DISTINCT week_key) FROM dim_date), 0)                     AS velocity_units_per_outlet_week,
       p.units_shipped,
       1.0 * sec.units / NULLIF(p.units_shipped, 0)                                         AS sell_through,
       RANK() OVER (ORDER BY sec.revenue DESC)                                              AS revenue_rank,
       RANK() OVER (PARTITION BY k.category ORDER BY sec.revenue DESC)                      AS rank_in_category
FROM sec
JOIN dim_sku k       ON k.sku_id = sec.sku_id
LEFT JOIN weighted w ON w.sku_id = sec.sku_id
LEFT JOIN prim p     ON p.sku_id = sec.sku_id
ORDER BY revenue_rank, k.sku_id;
