-- Run after Silver COPY and the run_info insert. Pad the first month and forecast horizon.
INSERT INTO gold.dim_date
SELECT d::date, date_trunc('month', d)::date, extract(year FROM d),
       extract(month FROM d), extract(isodow FROM d)
FROM generate_series(
  (SELECT date_trunc('month',min(order_purchase_timestamp)) FROM silver.orders),
  (SELECT (as_of+horizon)::timestamp FROM gold.run_info), interval '1 day'
) AS days(d);
INSERT INTO gold.dim_category
SELECT DISTINCT coalesce(p.product_category_name,'unknown'),
       coalesce(t.product_category_name_english,p.product_category_name,'unknown')
FROM silver.products p LEFT JOIN silver.translation t USING(product_category_name);
INSERT INTO gold.dim_product
SELECT p.product_id,c.category_id,c.category_name,p.product_weight_g
FROM silver.products p JOIN gold.dim_category c ON coalesce(p.product_category_name,'unknown')=c.category_id;
INSERT INTO gold.dim_customer
SELECT customer_id,customer_unique_id,customer_city,customer_state,customer_zip_code_prefix FROM silver.customers;
INSERT INTO gold.dim_seller
SELECT seller_id,seller_city,seller_state,seller_zip_code_prefix FROM silver.sellers;

-- Aggregate once per order to avoid weighting an order by its number of products or payments.
INSERT INTO gold.fact_orders
WITH basket AS (
 SELECT order_id, sum(price) AS revenue, count(*) AS units
 FROM silver.order_items GROUP BY order_id
)
SELECT order_id, customer_id, order_purchase_timestamp::date, order_delivered_customer_date::date,
       order_estimated_delivery_date::date,
       extract(epoch FROM order_delivered_customer_date-order_purchase_timestamp)/86400.0,
       order_delivered_customer_date::date > order_estimated_delivery_date::date,
       revenue, units
FROM silver.orders JOIN basket USING(order_id)
WHERE order_status='delivered';

INSERT INTO gold.fact_order_items
SELECT order_id, order_item_id, product_id, seller_id, customer_id, purchase_date, price, freight_value
FROM gold.fact_orders JOIN silver.order_items USING(order_id);
INSERT INTO gold.fact_daily_demand
SELECT product_id,purchase_date,count(*),sum(price) FROM gold.fact_order_items GROUP BY 1,2;
INSERT INTO gold.fact_monthly_demand
SELECT product_id,date_trunc('month',demand_date::timestamp)::date,sum(units),sum(revenue)
FROM gold.fact_daily_demand GROUP BY 1,2;

-- All purchase attempts. Final order status would be unknown on the day of purchase.
INSERT INTO gold.fact_purchase_demand
SELECT product_id, order_purchase_timestamp::date, count(*)
FROM silver.orders JOIN silver.order_items USING(order_id)
WHERE order_purchase_timestamp::date <= (SELECT as_of FROM gold.run_info)
GROUP BY 1,2;
ANALYZE gold.fact_orders;
ANALYZE gold.fact_order_items;
