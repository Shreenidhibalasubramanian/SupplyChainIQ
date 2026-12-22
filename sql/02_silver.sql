CREATE SCHEMA silver;
CREATE TABLE silver.customers (
 customer_id text PRIMARY KEY, customer_unique_id text NOT NULL,
 customer_zip_code_prefix text NOT NULL, customer_city text NOT NULL, customer_state text NOT NULL
);
CREATE TABLE silver.sellers (
 seller_id text PRIMARY KEY, seller_zip_code_prefix text NOT NULL,
 seller_city text NOT NULL, seller_state text NOT NULL
);
CREATE TABLE silver.products (
 product_id text PRIMARY KEY, product_category_name text,
 product_name_lenght int, product_description_lenght int, product_photos_qty int,
 product_weight_g int CHECK (product_weight_g>=0), product_length_cm int,
 product_height_cm int, product_width_cm int
);
CREATE TABLE silver.translation (
 product_category_name text PRIMARY KEY, product_category_name_english text NOT NULL
);
CREATE TABLE silver.orders (
 order_id text PRIMARY KEY, customer_id text NOT NULL REFERENCES silver.customers,
 order_status text NOT NULL, order_purchase_timestamp timestamp NOT NULL,
 order_approved_at timestamp, order_delivered_carrier_date timestamp,
 order_delivered_customer_date timestamp, order_estimated_delivery_date timestamp NOT NULL,
 CHECK (order_delivered_customer_date >= order_purchase_timestamp)
);
CREATE TABLE silver.order_items (
 order_id text REFERENCES silver.orders, order_item_id int CHECK (order_item_id>0),
 product_id text NOT NULL REFERENCES silver.products, seller_id text NOT NULL REFERENCES silver.sellers,
 shipping_limit_date timestamp NOT NULL, price numeric(14,2) NOT NULL CHECK (price>=0),
 freight_value numeric(14,2) NOT NULL CHECK (freight_value>=0),
 PRIMARY KEY(order_id,order_item_id)
);
CREATE TABLE silver.order_payments (
 order_id text REFERENCES silver.orders, payment_sequential int, payment_type text NOT NULL,
 payment_installments int NOT NULL, payment_value numeric(14,2) NOT NULL CHECK (payment_value>=0),
 PRIMARY KEY(order_id, payment_sequential)
);
CREATE TABLE silver.order_reviews (
 review_id text, order_id text REFERENCES silver.orders, review_score int NOT NULL CHECK (review_score BETWEEN 1 AND 5),
 review_comment_title text, review_comment_message text,
 review_creation_date timestamp NOT NULL, review_answer_timestamp timestamp NOT NULL,
 PRIMARY KEY(review_id, order_id)
);
CREATE TABLE silver.geolocation (
 geolocation_zip_code_prefix text NOT NULL,
 geolocation_lat double precision NOT NULL CHECK (abs(geolocation_lat)<=90),
 geolocation_lng double precision NOT NULL CHECK (abs(geolocation_lng)<=180),
 geolocation_city text NOT NULL, geolocation_state text NOT NULL
);
CREATE INDEX geo_zip ON silver.geolocation(geolocation_zip_code_prefix);
CREATE INDEX reviews_order ON silver.order_reviews(order_id);
