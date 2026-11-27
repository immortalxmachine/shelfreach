-- Outlet coverage = outlets billed at least once / outlets in the universe, per territory.
WITH universe AS (
    SELECT o.outlet_id, d.territory_id
    FROM dim_outlet o
    JOIN dim_distributor d ON d.distributor_id = o.distributor_id
),
billed AS (
    SELECT outlet_id, SUM(net_amount) AS revenue
    FROM fact_sales
    GROUP BY outlet_id
)
SELECT t.territory_id,
       t.territory_name,
       COUNT(u.outlet_id)                                       AS universe_outlets,
       COUNT(b.outlet_id)                                       AS billed_outlets,
       1.0 * COUNT(b.outlet_id) / NULLIF(COUNT(u.outlet_id), 0) AS outlet_coverage,
       COALESCE(SUM(b.revenue), 0)                              AS revenue,
       1.0 * SUM(b.revenue) / NULLIF(COUNT(b.outlet_id), 0)     AS sales_per_billed_outlet
FROM universe u
JOIN dim_territory t ON t.territory_id = u.territory_id
LEFT JOIN billed b ON b.outlet_id = u.outlet_id
GROUP BY t.territory_id, t.territory_name
ORDER BY t.territory_id;
