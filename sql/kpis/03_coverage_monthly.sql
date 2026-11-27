-- Monthly outlet coverage: outlets billed in the month / outlet universe.
-- Stricter than period coverage: an outlet must order in a month to count for that month.
SELECT year_month,
       COUNT(DISTINCT outlet_id)                                                      AS billed_outlets,
       (SELECT COUNT(*) FROM dim_outlet)                                              AS universe_outlets,
       1.0 * COUNT(DISTINCT outlet_id) / NULLIF((SELECT COUNT(*) FROM dim_outlet), 0) AS outlet_coverage,
       SUM(net_amount)                                                                AS revenue
FROM fact_sales
GROUP BY year_month
ORDER BY year_month;
