-- Rep productivity: beat compliance, strike rate, lines per call.
--   beat compliance = visited / planned
--   strike rate     = productive visits / planned visits (productive = visited AND outlet billed that week)
--   lines per call  = distinct SKUs billed / productive visits
WITH outlet_week AS (
    SELECT outlet_id, week_key, COUNT(DISTINCT sku_id) AS lines, SUM(net_amount) AS amount
    FROM fact_sales
    GROUP BY outlet_id, week_key
),
calls AS (
    SELECT v.rep_id,
           v.visited,
           CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN 1 ELSE 0 END AS productive,
           CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN ow.lines ELSE 0 END AS lines,
           CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN ow.amount ELSE 0 END AS amount
    FROM fact_visits v
    LEFT JOIN outlet_week ow ON ow.outlet_id = v.outlet_id AND ow.week_key = v.week_key
)
SELECT r.rep_id,
       r.rep_name,
       r.distributor_id,
       COUNT(*)                                           AS planned_visits,
       SUM(c.visited)                                     AS actual_visits,
       SUM(c.productive)                                  AS productive_visits,
       1.0 * SUM(c.visited) / NULLIF(COUNT(*), 0)         AS beat_compliance,
       1.0 * SUM(c.productive) / NULLIF(COUNT(*), 0)      AS strike_rate,
       1.0 * SUM(c.lines) / NULLIF(SUM(c.productive), 0)  AS lines_per_call,
       1.0 * SUM(c.amount) / NULLIF(SUM(c.productive), 0) AS revenue_per_productive_call,
       RANK() OVER (ORDER BY 1.0 * SUM(c.productive) / NULLIF(COUNT(*), 0) DESC) AS strike_rate_rank
FROM calls c
JOIN dim_rep r ON r.rep_id = c.rep_id
GROUP BY r.rep_id, r.rep_name, r.distributor_id
ORDER BY r.rep_id;
