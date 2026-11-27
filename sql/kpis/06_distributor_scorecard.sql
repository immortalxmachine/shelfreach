-- Distributor scorecard with RANK(): overall and within territory.
WITH sales AS (
    SELECT o.distributor_id,
           SUM(f.net_amount)            AS revenue,
           COUNT(DISTINCT f.outlet_id)  AS billed_outlets,
           COUNT(DISTINCT f.invoice_no) AS invoices,
           COUNT(*)                     AS lines
    FROM fact_sales f
    JOIN dim_outlet o ON o.outlet_id = f.outlet_id
    GROUP BY o.distributor_id
),
universe AS (
    SELECT distributor_id, COUNT(*) AS universe_outlets FROM dim_outlet GROUP BY distributor_id
),
outlet_week AS (
    SELECT DISTINCT outlet_id, week_key FROM fact_sales
),
calls AS (
    SELECT o.distributor_id,
           COUNT(*)       AS planned_visits,
           SUM(v.visited) AS actual_visits,
           SUM(CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN 1 ELSE 0 END) AS productive_visits
    FROM fact_visits v
    JOIN dim_outlet o ON o.outlet_id = v.outlet_id
    LEFT JOIN outlet_week ow ON ow.outlet_id = v.outlet_id AND ow.week_key = v.week_key
    GROUP BY o.distributor_id
)
SELECT d.distributor_id,
       d.distributor_name,
       t.territory_name,
       u.universe_outlets,
       COALESCE(s.billed_outlets, 0)                                       AS billed_outlets,
       1.0 * COALESCE(s.billed_outlets, 0) / NULLIF(u.universe_outlets, 0) AS outlet_coverage,
       COALESCE(s.revenue, 0)                                              AS revenue,
       1.0 * s.revenue / NULLIF(s.billed_outlets, 0)                       AS sales_per_billed_outlet,
       1.0 * s.lines / NULLIF(s.invoices, 0)                               AS lines_per_invoice,
       1.0 * c.actual_visits / NULLIF(c.planned_visits, 0)                 AS beat_compliance,
       1.0 * c.productive_visits / NULLIF(c.planned_visits, 0)             AS strike_rate,
       RANK() OVER (ORDER BY COALESCE(s.revenue, 0) DESC)                  AS revenue_rank,
       RANK() OVER (PARTITION BY d.territory_id ORDER BY COALESCE(s.revenue, 0) DESC) AS rank_in_territory
FROM dim_distributor d
JOIN dim_territory t ON t.territory_id = d.territory_id
JOIN universe u      ON u.distributor_id = d.distributor_id
LEFT JOIN sales s    ON s.distributor_id = d.distributor_id
LEFT JOIN calls c    ON c.distributor_id = d.distributor_id
ORDER BY revenue_rank, d.distributor_id;
