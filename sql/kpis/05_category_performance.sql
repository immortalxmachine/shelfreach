-- Category mix: revenue share and how widely each category is stocked.
SELECT k.category,
       COUNT(DISTINCT f.sku_id)                                                         AS active_skus,
       SUM(f.quantity)                                                                  AS units,
       SUM(f.net_amount)                                                                AS revenue,
       1.0 * SUM(f.net_amount) / NULLIF((SELECT SUM(net_amount) FROM fact_sales), 0)    AS revenue_share,
       1.0 * COUNT(DISTINCT f.outlet_id) / NULLIF((SELECT COUNT(*) FROM dim_outlet), 0) AS numeric_distribution
FROM fact_sales f
JOIN dim_sku k ON k.sku_id = f.sku_id
GROUP BY k.category
ORDER BY revenue DESC;
