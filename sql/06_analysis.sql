-- Delivered sales and coverage of the delivery KPI.
SELECT * FROM gold.v_overview;
SELECT count(delivery_days) AS measured, count(*) FILTER(WHERE is_late) AS late FROM gold.fact_orders;
SELECT * FROM gold.v_growth ORDER BY month_start;
SELECT * FROM gold.v_region ORDER BY revenue DESC;
SELECT * FROM gold.v_seller_performance ORDER BY revenue DESC LIMIT 10;
WITH ranked AS (
 SELECT *,dense_rank() OVER(PARTITION BY category_name ORDER BY units DESC) AS position
 FROM gold.v_product_performance
)
SELECT * FROM ranked WHERE position<=3 ORDER BY category_name,position,product_id;
SELECT stock_status,count(*) AS products,sum(reorder_quantity) AS simulated_units
 FROM gold.fact_replenishment GROUP BY 1;
SELECT * FROM gold.v_supplier_performance ORDER BY late_pct DESC;
SELECT * FROM gold.forecast_metrics ORDER BY split,mae;
