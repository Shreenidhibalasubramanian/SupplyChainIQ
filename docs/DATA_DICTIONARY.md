# SupplyChainIQ data dictionary

Start by asking *what does one row mean?* An order, a payment and a review each describe a different event, even when they share an ID. The sections below map all nine CSV headers, the reporting model and its calculated outputs. Amounts are in Brazilian reais (BRL). A unit is an item line. A day means a calendar day unless a field explicitly measures elapsed time.

## Choosing the right source

| Business question | Table | Interpretation |
|---|---|---|
| What did customers request? | `gold.fact_purchase_demand` | Units on recorded item lines by purchase date, including orders later canceled. The forecasting target. |
| What merchandise sales were fulfilled? | `gold.fact_daily_demand` | Units and item prices on delivered orders by purchase date. Used for historical inventory statistics. |
| How long did buyers wait? | `gold.fact_orders` | Elapsed purchase-to-delivery time per delivered checkout. Count each checkout once. |
| Did the model generalize? | `gold.forecast_metrics` | Cohort scores on validation and test periods. Future rows have no known actuals. |
| What could we reorder under the scenario? | `gold.fact_replenishment` | Decisions based on generated balances and supplier assumptions. Every row is simulated. |

The `source` value in `gold.run_info` distinguishes the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) from a synthetic `demo` run. Even in an `olist` run, supplier assignments, receipts and inventory balances are artificial. No input file measures lost sales, on-shelf availability, warehouse stockouts or replenishment orders. The two demand series can legitimately disagree.

## Bronze and Silver

Bronze stores the incoming fields as text. Silver uses the source column names and the types below. The layer prefix selects the representation, for example `bronze.order_items` or `silver.order_items`. Identifiers and postal prefixes are text even when they contain only digits. An absent value means unknown or inapplicable. Do not silently interpret it as a numeric zero.

`src/contract.py` lists the 52 column occurrences in file order. `src/ingestion.py` checks names and order before loading. This matters because the bulk loader maps columns by position. Its `clean()` function drops exact duplicate rows, trims identifying fields, zero-pads postal prefixes to five characters, uppercases state codes and lowercases order status. It rejects conflicting duplicate keys, invalid numeric values and invalid dates. More than two decimal places are rejected for BRL amounts.

The source contract permits absent approval, carrier handoff and customer delivery timestamps. It also permits missing product attributes other than the ID, plus optional review titles and comments. A delivered order with a missing receipt time is counted in the quality profile. Its unknown elapsed time must never be treated as a zero-day delivery.

`stage()` checks order-to-customer, item-to-order, item-to-product, item-to-seller, review-to-order and payment-to-order references. It requires at least one delivered checkout, with at least one line for every such checkout. It writes one cleaned CSV per table and returns a profile with record counts, duplicate counts, source nulls, cleaned types and a file digest.

`bronze.manifest` records one entry per input file.

| Column | Type | Meaning |
|---|---|---|
| `file_name` | text | CSV basename, used to identify the original extract |
| `source` | text | `olist` or `demo` |
| `loaded_at` | timestamptz | Ingestion instant with time zone |
| `row_count` | bigint | Data records before cleaning, excluding the header |
| `sha256` | text | SHA-256 file digest for detecting changes between extracts |

### Observed source profile

These counts come from the nine inspected Olist CSVs, before loading Gold. Compare your own run's checksums and row counts with this extract before assuming your totals will match. Demo files deliberately have different cardinalities.

| Table | Input records | Silver records | Exact repeats removed |
|---|---:|---:|---:|
| `customers` | 99,441 | 99,441 | 0 |
| `sellers` | 3,095 | 3,095 | 0 |
| `products` | 32,951 | 32,951 | 0 |
| `translation` | 71 | 71 | 0 |
| `orders` | 99,441 | 99,441 | 0 |
| `order_items` | 112,650 | 112,650 | 0 |
| `order_payments` | 103,886 | 103,886 | 0 |
| `order_reviews` | 99,224 | 99,224 | 0 |
| `geolocation` | 1,000,163 | 738,332 | 261,831 |
| **All files** | **1,550,922** | **1,289,091** | **261,831** |

The 96,478 orders marked delivered include eight with no customer receipt timestamp. The sales totals include them while elapsed-time and late-rate calculations have 96,470 measured orders. Among all products, 610 lack categories and two lack weight. The geolocation screen flagged 33 cleaned observations outside the coarse bounding box. None of these observations justifies inventing a replacement event.

### Orders

`olist_orders_dataset.csv` → `orders`. One checkout per `order_id`. An order's status and delivery timestamps may describe information learned well after purchase.

| Column | Silver type | Meaning |
|---|---|---|
| `order_id` | text | Checkout key shared with items, payments and reviews |
| `customer_id` | text | Order-linked customer key into `customers` |
| `order_status` | text | Recorded final state such as `delivered` or `canceled` |
| `order_purchase_timestamp` | timestamp | When the customer placed the order, used to assign its reporting date |
| `order_approved_at` | timestamp | Approval event if present |
| `order_delivered_carrier_date` | timestamp | Handoff to a logistics carrier if recorded |
| `order_delivered_customer_date` | timestamp | Actual receipt by the customer if recorded |
| `order_estimated_delivery_date` | timestamp | Promised customer delivery date, compared at calendar-day precision |

### Order items

`olist_order_items_dataset.csv` → `order_items`. One unit per `(order_id, order_item_id)`. The same product can legitimately appear more than once in an order.

| Column | Silver type | Meaning |
|---|---|---|
| `order_id` | text | Parent checkout |
| `order_item_id` | integer | Line number within the checkout |
| `product_id` | text | Purchased item in `products` |
| `seller_id` | text | Marketplace seller in `sellers` |
| `shipping_limit_date` | timestamp | Seller's shipping deadline, separate from customer delivery and supplier receipt dates |
| `price` | numeric(14,2) | Merchandise value for this unit, in BRL |
| `freight_value` | numeric(14,2) | Freight allocated to this line, excluded from merchandise revenue |

### Customers

`olist_customers_dataset.csv` → `customers`. One row per `customer_id`. This ID links to an order. Use the separate shopper identifier for repeat behavior.

| Column | Silver type | Meaning |
|---|---|---|
| `customer_id` | text | Key referenced by orders |
| `customer_unique_id` | text | Pseudonymous shopper identifier that can recur across orders |
| `customer_zip_code_prefix` | text | Initial postal digits, retained as a code |
| `customer_city` | text | Customer city label |
| `customer_state` | text | Customer state code, used for regional sales |

### Sellers

`olist_sellers_dataset.csv` → `sellers`. One marketplace merchant per `seller_id`. A seller provides an order line. No source column identifies a warehouse replenishment supplier.

| Column | Silver type | Meaning |
|---|---|---|
| `seller_id` | text | Marketplace merchant key referenced by items |
| `seller_zip_code_prefix` | text | Merchant postal prefix |
| `seller_city` | text | Merchant city |
| `seller_state` | text | Merchant state code |

### Products

`olist_products_dataset.csv` → `products`. One catalog entry per `product_id`. The two `lenght` spellings below match the CSV exactly. The source gives character counts rather than readable product titles.

| Column | Silver type | Meaning |
|---|---|---|
| `product_id` | text | Product identifier, used as the planning SKU |
| `product_category_name` | text | Portuguese category label used to look up English text |
| `product_name_lenght` | integer | Number of characters in the product name |
| `product_description_lenght` | integer | Number of characters in the description |
| `product_photos_qty` | integer | Number of product photos |
| `product_weight_g` | integer | Weight in grams |
| `product_length_cm` | integer | Length in centimeters |
| `product_height_cm` | integer | Height in centimeters |
| `product_width_cm` | integer | Width in centimeters |

### Payments

`olist_order_payments_dataset.csv` → `order_payments`. Each payment sequence is scoped to an order. An order can have several payment methods.

| Column | Silver type | Meaning |
|---|---|---|
| `order_id` | text | Checkout being paid for |
| `payment_sequential` | integer | Sequence number for this order's payment entry |
| `payment_type` | text | Method such as credit card or voucher |
| `payment_installments` | integer | Number of installments recorded for the method |
| `payment_value` | numeric(14,2) | BRL paid on the entry. Do not multiply by installments. |

Two item lines and three payment entries on the same checkout produce six pairs in a direct join. Sum payments by order before comparing them to order-level merchandise plus freight.

### Reviews

`olist_order_reviews_dataset.csv` → `order_reviews`. Each review observation is keyed by `(review_id, order_id)` after exact duplicate removal. Neither ID alone is treated as a unique review key.

| Column | Silver type | Meaning |
|---|---|---|
| `review_id` | text | Source review identifier |
| `order_id` | text | Reviewed checkout |
| `review_score` | integer | Rating from 1 to 5 |
| `review_comment_title` | text | Optional free-text headline |
| `review_comment_message` | text | Optional comment, which can include commas and line breaks |
| `review_creation_date` | timestamp | Creation of the review request |
| `review_answer_timestamp` | timestamp | Recorded customer response time |

Use a CSV parser to count records. A line count may overstate the number of reviews because quoted comments can occupy several lines.

### Geolocation

`olist_geolocation_dataset.csv` → `geolocation`. One coordinate observation. Many points can share a postal prefix. Summarize them before attaching a single location to a customer or merchant. Coordinates outside the physical latitude or longitude bounds fail validation. A coarse Brazil bounding box flags possible geographic outliers for review without silently moving them.

| Column | Silver type | Meaning |
|---|---|---|
| `geolocation_zip_code_prefix` | text | Postal prefix shared with customer and seller records |
| `geolocation_lat` | double precision | Latitude in decimal degrees |
| `geolocation_lng` | double precision | Longitude in decimal degrees |
| `geolocation_city` | text | Local city label |
| `geolocation_state` | text | State code |

### Category translation

`product_category_name_translation.csv` → `translation`. Lookup by Portuguese category text. A missing translation can be handled without dropping the product.

| Column | Silver type | Meaning |
|---|---|---|
| `product_category_name` | text | Portuguese source key |
| `product_category_name_english` | text | English label used where available |

## Gold model

All following objects use the `gold` schema. In the field tables, `float8` means PostgreSQL double precision and `bool` means Boolean. For reporting, use decimal money, whole physical units and unrounded model estimates. Round a suggested purchase only when converting it into an orderable quantity.

### Run and dimensions

| Table and grain | Columns and types | Meaning and relationships |
|---|---|---|
| `run_info`, one published run | `source` text, `as_of` date, `loaded_at` timestamptz, `service_z` float8, `horizon` integer | Data source, final observation date, load instant, safety factor and forecast length in calendar days. The pipeline uses the date of the last purchase that resulted in delivery as the observation cutoff. This can be years earlier than the load instant. |
| `dim_category`, one category | `category_id` text, `category_name` text | ID is the original Portuguese category key or `unknown`. Display text uses English when available, otherwise the source key or `unknown`. |
| `dim_product`, one SKU | `product_id` text, `category_id` text, `category_name` text, `weight_g` integer | Product key, reference to `dim_category`, readable category and optional weight in grams. The same product can be sold by different merchants. |
| `dim_customer`, one customer record | `customer_id` text, `customer_unique_id` text, `city` text, `state` text, `zip_prefix` text | Order-linked key, shopper identifier, customer locality, state code and postal prefix. |
| `dim_seller`, one merchant | `seller_id` text, `city` text, `state` text, `zip_prefix` text | Merchant key and its city, state code and postal prefix. |
| `dim_date`, one calendar date | `calendar_date` date, `month_start` date, `year` integer, `month` integer, `day_of_week` integer | Calendar key, first date of the month, year, month 1–12, and ISO weekday 1 Monday through 7 Sunday. The calendar starts at the beginning of the earliest purchase month and extends through the forecast horizon. Python's model feature uses 0 Monday through 6 Sunday. |
| `dim_supplier`, one simulated supplier | `supplier_id` text, `supplier_name` text, `lead_time_days` integer, `is_simulated` bool | Fictional ID and label, nominal lead time in days and a true simulation flag. Joins to generated deliveries and stock assignments. |

### Delivered checkouts and items

`fact_orders` contains one row per qualifying `order_id`. `fact_order_items` has the finer key `(order_id, order_item_id)`. Both tables group events by purchase date. Neither payment totals nor review details are joined into the revenue calculation.

| Field | Type | Tables and meaning |
|---|---|---|
| `order_id` | text | Both. Associates an item with its delivered checkout. |
| `customer_id` | text | Both. Key into `dim_customer`. |
| `purchase_date` | date | Both. Day of purchase, related to `dim_date.calendar_date`. |
| `order_item_id` | integer | Items. Sequence number within this checkout. |
| `product_id` | text | Items. Key into `dim_product`. |
| `seller_id` | text | Items. Key into `dim_seller`. |
| `price` | numeric(14,2) | Items. BRL merchandise amount per line. |
| `freight_value` | numeric(14,2) | Items. BRL freight per line. |
| `delivered_date` | date | Orders. Customer receipt date if known. |
| `estimated_date` | date | Orders. Expected delivery date. |
| `delivery_days` | float8 | Orders. Elapsed time in days including fractions, from purchase timestamp to actual receipt. |
| `is_late` | bool | Orders. True when actual delivery day is after the expected day. A delivery later on the promised date is on time. |
| `revenue` | numeric(16,2) | Orders. Sum of the checkout's item prices in BRL. Excludes freight, and no margin is inferred. |
| `units` | integer | Orders. Number of item lines in the checkout. |

### Product demand

Each demand fact has `product_id` (text, referencing `dim_product`) plus the relevant date as its grain. A missing row is different from a recorded zero. The forecasting and inventory calculations count internal gaps after the relevant first observation as zero observed units. Neither calculation proves that stock was available.

| Table | Date key | Measures | Included population |
|---|---|---|---|
| `fact_purchase_demand` | `demand_date` date | `units` integer | Recorded item requests by purchase day through the cutoff, independent of final delivery status. An order without item lines contributes no known product demand. |
| `fact_daily_demand` | `demand_date` date | `units` integer, `revenue` numeric(16,2) | Delivered lines and their merchandise amount by purchase day. Historical input to the inventory engine. |
| `fact_monthly_demand` | `month_start` date | `units` integer, `revenue` numeric(16,2) | Corresponding delivered totals grouped by the first day of each purchase month. |

### Predictions and evaluation

`fact_forecast` records one prediction for a product, date, model and split. Validation and test days can recur across models. A future product-day has just the selected prediction. The same `moving_average` label can be a scored candidate or the fallback for a product outside the comparison cohort.

| Column | Type | Meaning |
|---|---|---|
| `product_id` | text | SKU in `dim_product` |
| `forecast_date` | date | Day being predicted, distinct from the day the code ran |
| `model` | text | `moving_average`, `seasonal_naive` or `random_forest` |
| `split` | text | `validation` for model choice, `test` for held-out scoring, `future` for forward projections |
| `predicted_units` | float8 | Expected gross requested units on the given date. Fractions are meaningful. |
| `actual_units` | float8 | Whole observed requests on an evaluation day, including zeros. Null in the future. |
| `is_selected` | bool | True for the chosen method on the evaluated cohort, or the effective future method on each product |

`forecast_metrics` contains one row per `(model, split)` on validation or test. No row is generated for a future period. Metrics describe the evaluation cohort as a whole. A product filter cannot turn a stored global score into a product-level score.

| Column | Type | Meaning |
|---|---|---|
| `model`, `split` | text | Candidate and evaluation period as defined above |
| `observations` | integer | Number of product-days scored for this candidate and split |
| `mae` | float8 | Mean absolute prediction error in units per product-day |
| `rmse` | float8 | Square root of mean squared error, in units per product-day |
| `wape` | float8 | Sum of absolute errors divided by sum of absolute actuals. Null if the denominator is zero. A ratio of 1.2 means 120%. |

### Simulated receipts and inventory

`fact_supplier_delivery` represents one completed simulated inbound delivery per `delivery_id`. Receipt timing is distinct from the Olist buyer delivery milestones. `src/inventory.py` generates the scenario with seed 2026.

| Column | Type | Meaning |
|---|---|---|
| `delivery_id` | text | Generated receipt key |
| `supplier_id` | text | Reference to `dim_supplier` |
| `ordered_date` | date | Simulated replenishment request date |
| `expected_date` | date | Promised arrival, calculated from the supplier's nominal lead time |
| `received_date` | date | Simulated arrival, offset from promise by −2 to +4 days |
| `is_simulated` | bool | Always true |

`fact_inventory_snapshot` represents one simulated balance per `(product_id, snapshot_date)`. Sum quantities across products for one snapshot only. Adding daily balances across several dates double-counts retained stock.

| Column | Type | Meaning |
|---|---|---|
| `product_id` | text | Catalog SKU |
| `snapshot_date` | date | Planning cutoff |
| `supplier_id` | text | Assigned supplier from the simulated dimension |
| `on_hand` | integer | Physical units assumed to be available |
| `on_order` | integer | Units assumed to be inbound |
| `backorders` | integer | Units already owed |
| `inventory_position` | integer | On hand + on order − backorders. Can be negative. |
| `is_simulated` | bool | Always true |

### Replenishment decisions

`fact_replenishment` uses the same product and snapshot key as `fact_inventory_snapshot`. Join on both fields. The historical rates come from delivered item lines, the projection estimates gross requests, and the actual decision depends on simulated supply.

| Column | Type | Meaning |
|---|---|---|
| `product_id` | text | Planning SKU |
| `snapshot_date` | date | Effective date of the suggestion |
| `observed_days` | integer | Calendar days since the first qualifying sale, including the cutoff and capped at 90. Zero when no delivered sale exists. |
| `avg_daily_demand` | float8 | Delivered units in the observed interval divided by observed days |
| `demand_std` | float8 | Sample standard deviation of daily delivered units, counting intervening zeros |
| `forecast_units` | float8 | Sum of selected future requests over the complete horizon |
| `lead_time_days` | integer | Assumed fixed supplier lead time in days |
| `safety_stock` | float8 | Service factor × daily standard deviation × square root of lead time |
| `reorder_point` | float8 | Average daily demand × lead time + buffer |
| `days_remaining` | float8 | On hand divided by average daily demand. Undefined for zero average demand. |
| `reorder_quantity` | integer | Rounded-up shortfall to target when action is triggered. Zero when no purchase is due, null when withheld. |
| `stock_status` | text | Decision band in the rule below |
| `is_simulated` | bool | Always true, including decisions based on Olist sales |

The planning rate is the greater of average delivered units per day and future requested units per day. Target stock covers the lead time and seven extra review days. In units, the formula is `buffer + rate × (lead + 7)`.

| First matching condition | Status | Decision |
|---|---|---|
| Fewer than 28 observed days or required planning inputs unavailable | `insufficient_data` | Hold the decision for review |
| Position below expected lead-time sales, or nonpositive position with positive planning rate | `critical` | Order up to target |
| Positive planning rate and position at or below reorder point | `reorder_soon` | Order up to target |
| Position above twice target | `excess` | No purchase |
| Remaining valid cases | `healthy` | No purchase |

### Reporting views

The views are defined in `sql/05_views.sql`. Identifiers and labels are text. Count and sum-of-unit fields use bigint. Revenue, averages of monetary values, late percentages and growth are numeric. Mean delivery time uses float8. The sales views report fulfilled merchandise revenue in BRL. Distinct order counts across product or category groups can overlap. A weighted overall late rate must use underlying order or receipt counts.

| View | Grain and output columns |
|---|---|
| `v_overview` | One row. `revenue` is merchandise value, `orders` counts checkouts, `units` counts lines, `average_order_value` is revenue divided by orders rounded to cents, `avg_delivery_days` averages elapsed delivery time and `late_pct` is the late percentage on a 0–100 scale. |
| `v_monthly_sales` | One `month_start` with `revenue`, `orders`, `units`. Use the first day of the purchase month, including partial boundary months. |
| `v_product_performance` | One `product_id` with `category_name`, `units`, `revenue` and distinct `orders`. |
| `v_category_performance` | One `category_name` with `revenue`, `units` and distinct `orders`. |
| `v_seller_performance` | One `seller_id` with `revenue`, `units` and distinct `orders`. Includes merchants with delivered sales. |
| `v_region` | One customer `state` with `revenue`, `orders` and `units`. |
| `v_growth` | One observed `month_start` (date), `revenue` and `mom_growth` (ratio). Growth stays null if the preceding calendar month is missing or has zero revenue. |
| `v_order_context` | One delivered `order_id` with `revenue`, sum of payment entries `paid` and average rating `mean_score` (both numeric). Missing payments or ratings leave nulls. |
| `v_supplier_performance` | One `supplier_id` with `supplier_name`, nominal `lead_time_days` (integer), receipt count `deliveries`, simulated mean `avg_lead_days` (numeric), `late_pct` on a 0–100 scale and `is_simulated` true. |

## Keys and common joins

- The DDL lives in `sql/01_bronze.sql`, `sql/02_silver.sql` and `sql/03_gold.sql`. `sql/04_transform.sql` populates dimensions, delivered sales and gross purchase requests. Python then supplies the model and simulation tables.
- `gold.run_info` has a unique index on a constant, permitting at most one published row. The load timestamp in this table identifies the active run. The schema does not retain prior forecasts after a refresh.
- `gold.fact_forecast` has a partial unique index on product and forecast date where `is_selected` is true. It prevents two selected predictions on a date. A coverage check is still necessary to detect a missing selection.
- Use `dim_date.calendar_date` for purchase, demand, forecast and snapshot dates. Delivery dates and supplier event dates can lie outside this horizon. Extending a date dimension may be necessary when reporting by those dates.
- The replenishment decision references the complete inventory key `(product_id, snapshot_date)`. In a tool limited to single-field relationships, use product and date dimensions to filter both facts or create a consistently derived composite key.
- Product revenue is additive across products. Product order count is not, because one checkout can include several products. Use `fact_orders` for an unfiltered checkout count and a distinct order count over filtered items for a product selection.

## Inspect the loaded contract

Run this query to see each column's physical type, precision, nullability and position, including inferred types on aggregate views. PostgreSQL may widen sums and counts. Use these database types when setting up a downstream import.

```sql
SELECT table_schema, table_name, ordinal_position, column_name, data_type,
       numeric_precision, numeric_scale, is_nullable
FROM information_schema.columns
WHERE table_schema IN ('bronze', 'silver', 'gold')
ORDER BY table_schema, table_name, ordinal_position;
```
