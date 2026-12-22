CREATE OR REPLACE VIEW gold.v_overview AS
SELECT sum(revenue) AS revenue, count(*) AS orders, sum(units) AS units,
       round(avg(revenue),2) AS average_order_value, avg(delivery_days) AS avg_delivery_days,
       100.0*avg(is_late::int) AS late_pct FROM gold.fact_orders;
CREATE OR REPLACE VIEW gold.v_monthly_sales AS
SELECT date_trunc('month',purchase_date::timestamp)::date AS month_start,
       sum(revenue) AS revenue, count(*) AS orders, sum(units) AS units
FROM gold.fact_orders GROUP BY 1;
CREATE OR REPLACE VIEW gold.v_product_performance AS
SELECT p.product_id, p.category_name, count(i.order_id) AS units, coalesce(sum(i.price),0) AS revenue,
       count(DISTINCT i.order_id) AS orders
FROM gold.dim_product p LEFT JOIN gold.fact_order_items i USING(product_id) GROUP BY 1,2;
CREATE OR REPLACE VIEW gold.v_category_performance AS
SELECT p.category_name, sum(i.price) AS revenue, count(*) AS units, count(DISTINCT order_id) AS orders
FROM gold.fact_order_items i JOIN gold.dim_product p USING(product_id) GROUP BY 1;
CREATE OR REPLACE VIEW gold.v_seller_performance AS
SELECT seller_id, sum(price) AS revenue, count(*) AS units, count(DISTINCT order_id) AS orders
FROM gold.fact_order_items GROUP BY 1;
CREATE OR REPLACE VIEW gold.v_region AS
SELECT c.state, sum(o.revenue) AS revenue, count(*) AS orders, sum(o.units) AS units
FROM gold.fact_orders o JOIN gold.dim_customer c USING(customer_id) GROUP BY 1;
CREATE OR REPLACE VIEW gold.v_supplier_performance AS
SELECT supplier_id, supplier_name, lead_time_days, count(delivery_id) AS deliveries,
       avg(received_date-ordered_date) AS avg_lead_days, 100.0*avg((received_date>expected_date)::int) AS late_pct,
       s.is_simulated
FROM gold.dim_supplier s LEFT JOIN gold.fact_supplier_delivery d USING(supplier_id) GROUP BY 1,2,3,7;

-- A missing previous calendar month has unknown growth.
CREATE OR REPLACE VIEW gold.v_growth AS
WITH base AS (
 SELECT *,lag(revenue) OVER (ORDER BY month_start) AS prior_revenue,
          lag(month_start) OVER (ORDER BY month_start) AS prior_month
 FROM gold.v_monthly_sales
)
SELECT month_start, revenue, CASE WHEN prior_month+interval '1 month'=month_start
       THEN (revenue-prior_revenue)/nullif(prior_revenue,0) END AS mom_growth FROM base;
CREATE OR REPLACE VIEW gold.v_order_context AS
WITH payments AS (SELECT order_id,sum(payment_value) AS paid FROM silver.order_payments GROUP BY 1),
ratings AS (SELECT order_id,avg(review_score) AS mean_score FROM silver.order_reviews GROUP BY 1)
SELECT o.order_id, o.revenue, p.paid, r.mean_score FROM gold.fact_orders o
LEFT JOIN payments p USING(order_id) LEFT JOIN ratings r USING(order_id);
