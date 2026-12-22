CREATE SCHEMA gold;
CREATE TABLE gold.run_info (
 source text NOT NULL CHECK (source IN ('olist','demo')), as_of date NOT NULL,
 loaded_at timestamptz NOT NULL, service_z float8 NOT NULL CHECK (service_z>=0),
 horizon int NOT NULL CHECK (horizon>0)
);
CREATE UNIQUE INDEX one_snapshot ON gold.run_info ((true));
CREATE TABLE gold.dim_date (
 calendar_date date PRIMARY KEY, month_start date NOT NULL, year int NOT NULL,
 month int NOT NULL, day_of_week int NOT NULL CHECK(day_of_week BETWEEN 1 AND 7)
);
CREATE TABLE gold.dim_category (category_id text PRIMARY KEY, category_name text NOT NULL);
CREATE TABLE gold.dim_product (
 product_id text PRIMARY KEY, category_id text NOT NULL REFERENCES gold.dim_category,
 category_name text NOT NULL, weight_g int
);
CREATE TABLE gold.dim_customer (
 customer_id text PRIMARY KEY, customer_unique_id text NOT NULL,
 city text NOT NULL, state text NOT NULL, zip_prefix text NOT NULL
);
CREATE TABLE gold.dim_seller (
 seller_id text PRIMARY KEY, city text NOT NULL, state text NOT NULL, zip_prefix text NOT NULL
);
CREATE TABLE gold.fact_orders (
 order_id text PRIMARY KEY, customer_id text NOT NULL REFERENCES gold.dim_customer,
 purchase_date date NOT NULL REFERENCES gold.dim_date, delivered_date date, estimated_date date,
 delivery_days float8 CHECK (delivery_days>=0), is_late boolean,
 revenue numeric(16,2) NOT NULL CHECK (revenue>=0), units int NOT NULL CHECK(units>0)
);
CREATE TABLE gold.fact_order_items (
 order_id text REFERENCES gold.fact_orders, order_item_id int,
 product_id text NOT NULL REFERENCES gold.dim_product, seller_id text NOT NULL REFERENCES gold.dim_seller,
 customer_id text NOT NULL REFERENCES gold.dim_customer, purchase_date date NOT NULL REFERENCES gold.dim_date,
 price numeric(14,2) NOT NULL, freight_value numeric(14,2) NOT NULL,
 PRIMARY KEY(order_id,order_item_id)
);
CREATE TABLE gold.fact_daily_demand (
 product_id text REFERENCES gold.dim_product, demand_date date REFERENCES gold.dim_date,
 units int NOT NULL CHECK(units>0), revenue numeric(16,2) NOT NULL, PRIMARY KEY(product_id,demand_date)
);
CREATE TABLE gold.fact_purchase_demand (
 product_id text REFERENCES gold.dim_product, demand_date date REFERENCES gold.dim_date,
 units int NOT NULL CHECK(units>0), PRIMARY KEY(product_id,demand_date)
);
CREATE TABLE gold.fact_monthly_demand (
 product_id text REFERENCES gold.dim_product, month_start date REFERENCES gold.dim_date,
 units int NOT NULL CHECK(units>0), revenue numeric(16,2) NOT NULL, PRIMARY KEY(product_id,month_start)
);
CREATE TABLE gold.fact_forecast (
 product_id text REFERENCES gold.dim_product, forecast_date date REFERENCES gold.dim_date,
 model text NOT NULL, split text NOT NULL CHECK (split IN ('validation','test','future')),
 predicted_units float8 NOT NULL CHECK(predicted_units>=0), actual_units float8 CHECK(actual_units>=0),
 is_selected boolean NOT NULL, PRIMARY KEY(product_id,forecast_date,model,split),
 CHECK ((split='future')=(actual_units IS NULL)), CHECK(split<>'future' OR is_selected)
);
CREATE TABLE gold.forecast_metrics (
 model text, split text CHECK(split IN ('validation','test')), observations int NOT NULL,
 mae float8 NOT NULL, rmse float8 NOT NULL, wape float8, PRIMARY KEY(model, split)
);
CREATE TABLE gold.dim_supplier (
 supplier_id text PRIMARY KEY, supplier_name text NOT NULL,
 lead_time_days int CHECK(lead_time_days>0), is_simulated boolean NOT NULL CHECK(is_simulated)
);
CREATE TABLE gold.fact_supplier_delivery (
 delivery_id text PRIMARY KEY, supplier_id text NOT NULL REFERENCES gold.dim_supplier,
 ordered_date date NOT NULL, expected_date date NOT NULL, received_date date NOT NULL,
 is_simulated boolean NOT NULL CHECK(is_simulated),
 CHECK (ordered_date<=expected_date AND ordered_date<=received_date)
);
CREATE TABLE gold.fact_inventory_snapshot (
 product_id text REFERENCES gold.dim_product, snapshot_date date REFERENCES gold.dim_date,
 supplier_id text NOT NULL REFERENCES gold.dim_supplier, on_hand int NOT NULL CHECK(on_hand>=0),
 on_order int NOT NULL CHECK(on_order>=0), backorders int NOT NULL CHECK(backorders>=0),
 inventory_position int NOT NULL, is_simulated boolean NOT NULL CHECK(is_simulated),
 PRIMARY KEY(product_id,snapshot_date), CHECK(inventory_position=on_hand+on_order-backorders)
);
CREATE TABLE gold.fact_replenishment (
 product_id text, snapshot_date date, observed_days int NOT NULL CHECK(observed_days>=0),
 avg_daily_demand float8, demand_std float8, forecast_units float8, lead_time_days int,
 safety_stock float8 CHECK(safety_stock>=0), reorder_point float8 CHECK(reorder_point>=0),
 days_remaining float8, reorder_quantity int CHECK(reorder_quantity>=0),
 stock_status text NOT NULL CHECK(stock_status IN ('critical','reorder_soon','healthy','excess','insufficient_data')),
 is_simulated boolean NOT NULL CHECK(is_simulated), PRIMARY KEY(product_id,snapshot_date),
 FOREIGN KEY(product_id,snapshot_date) REFERENCES gold.fact_inventory_snapshot,
 CHECK ((stock_status='insufficient_data')=(reorder_quantity IS NULL))
);
CREATE INDEX orders_day ON gold.fact_orders(purchase_date);
CREATE INDEX items_product ON gold.fact_order_items(product_id);
CREATE INDEX items_seller ON gold.fact_order_items(seller_id);
CREATE INDEX items_customer ON gold.fact_order_items(customer_id);
CREATE INDEX stock_priorities ON gold.fact_replenishment(stock_status,reorder_quantity DESC);
CREATE UNIQUE INDEX one_prediction ON gold.fact_forecast(product_id,forecast_date) WHERE is_selected;
