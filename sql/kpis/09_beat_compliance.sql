-- Beat-plan compliance per beat (one beat = one rep-day): visited vs planned outlet calls.
SELECT b.beat_id,
       b.rep_id,
       b.weekday,
       COUNT(*)                                   AS planned_visits,
       SUM(v.visited)                             AS actual_visits,
       COUNT(*) - SUM(v.visited)                  AS missed_visits,
       1.0 * SUM(v.visited) / NULLIF(COUNT(*), 0) AS beat_compliance
FROM fact_visits v
JOIN dim_beat b ON b.beat_id = v.beat_id
GROUP BY b.beat_id, b.rep_id, b.weekday
ORDER BY beat_compliance, b.beat_id;
