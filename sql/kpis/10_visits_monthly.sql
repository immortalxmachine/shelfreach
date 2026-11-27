-- Monthly trend of beat compliance and strike rate.
WITH outlet_week AS (
    SELECT DISTINCT outlet_id, week_key FROM fact_sales
)
SELECT v.year_month,
       COUNT(*)                                                                    AS planned_visits,
       SUM(v.visited)                                                              AS actual_visits,
       SUM(CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN 1 ELSE 0 END) AS productive_visits,
       1.0 * SUM(v.visited) / NULLIF(COUNT(*), 0)                                  AS beat_compliance,
       1.0 * SUM(CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN 1 ELSE 0 END)
           / NULLIF(COUNT(*), 0)                                                   AS strike_rate
FROM fact_visits v
LEFT JOIN outlet_week ow ON ow.outlet_id = v.outlet_id AND ow.week_key = v.week_key
GROUP BY v.year_month
ORDER BY v.year_month;
