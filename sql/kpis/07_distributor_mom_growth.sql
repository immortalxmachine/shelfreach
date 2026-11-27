-- Month-over-month revenue growth per distributor using LAG().
WITH monthly AS (
    SELECT o.distributor_id, f.year_month, SUM(f.net_amount) AS revenue
    FROM fact_sales f
    JOIN dim_outlet o ON o.outlet_id = f.outlet_id
    GROUP BY o.distributor_id, f.year_month
),
with_prev AS (
    SELECT distributor_id,
           year_month,
           revenue,
           LAG(revenue) OVER (PARTITION BY distributor_id ORDER BY year_month) AS prev_revenue
    FROM monthly
)
SELECT distributor_id,
       year_month,
       revenue,
       prev_revenue,
       1.0 * (revenue - prev_revenue) / NULLIF(prev_revenue, 0) AS mom_growth
FROM with_prev
ORDER BY distributor_id, year_month;
