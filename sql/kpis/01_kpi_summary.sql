-- Headline KPIs for the whole account (one row).
-- Portable SQL: runs unchanged on SQLite (>= 3.25) and PostgreSQL.
-- 1.0 * x / NULLIF(y, 0) forces decimal division and avoids divide-by-zero.
WITH outlet_week AS (            -- what each outlet bought each week (REAL sales)
    SELECT outlet_id, week_key, COUNT(DISTINCT sku_id) AS lines
    FROM fact_sales
    GROUP BY outlet_id, week_key
),
calls AS (                       -- each planned call, productive if visited AND the outlet billed that week
    SELECT v.visited,
           CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN 1 ELSE 0 END AS productive,
           CASE WHEN v.visited = 1 AND ow.outlet_id IS NOT NULL THEN ow.lines ELSE 0 END AS lines
    FROM fact_visits v
    LEFT JOIN outlet_week ow ON ow.outlet_id = v.outlet_id AND ow.week_key = v.week_key
)
SELECT
    (SELECT SUM(net_amount) FROM fact_sales)                            AS total_revenue,
    (SELECT COUNT(*) FROM fact_sales)                                   AS sales_lines,
    (SELECT COUNT(DISTINCT invoice_no) FROM fact_sales)                 AS invoices,
    (SELECT COUNT(*) FROM dim_outlet)                                   AS universe_outlets,
    (SELECT COUNT(DISTINCT outlet_id) FROM fact_sales)                  AS billed_outlets,
    1.0 * (SELECT COUNT(DISTINCT outlet_id) FROM fact_sales)
        / NULLIF((SELECT COUNT(*) FROM dim_outlet), 0)                  AS outlet_coverage,
    1.0 * (SELECT SUM(net_amount) FROM fact_sales)
        / NULLIF((SELECT COUNT(DISTINCT outlet_id) FROM fact_sales), 0) AS sales_per_billed_outlet,
    (SELECT COUNT(DISTINCT sku_id) FROM fact_sales)                     AS active_skus,
    COUNT(*)                                                            AS planned_visits,
    SUM(visited)                                                        AS actual_visits,
    SUM(productive)                                                     AS productive_visits,
    1.0 * SUM(visited) / NULLIF(COUNT(*), 0)                            AS beat_compliance,
    1.0 * SUM(productive) / NULLIF(COUNT(*), 0)                         AS strike_rate,
    1.0 * SUM(productive) / NULLIF(SUM(visited), 0)                     AS visit_conversion,
    1.0 * SUM(lines) / NULLIF(SUM(productive), 0)                       AS lines_per_call
FROM calls;
