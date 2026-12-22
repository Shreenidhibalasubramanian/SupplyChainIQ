# Open the SupplyChainIQ Power BI report

The [editable project](powerbi/SupplyChainIQ.pbip) contains five 1280 × 720 report pages, 59 visuals and controls, a semantic model with 17 tables, 22 relationships and 37 DAX measures. The project keeps the report and model readable in Git. Its local data cache is excluded.

## First refresh on Windows

1. Extract the complete archive to a short path such as `C:\SupplyChainIQ`. Keep `SupplyChainIQ.pbip`, `SupplyChainIQ.Report` and `SupplyChainIQ.SemanticModel` together inside `dashboard\powerbi`. A Git checkout needs a successful pipeline run first. The private download already contains the Gold CSVs.
2. Open `dashboard\powerbi\SupplyChainIQ.pbip` with a current Power BI Desktop. If your version lists Power BI Projects or enhanced report format under **Options → Preview features**, enable the required format and restart Desktop. See [Microsoft’s project documentation](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview).
3. Select **Home → Transform data → Edit parameters**. Set `GoldFolder` to the folder containing `run_info.csv` and the other 16 tables. The default is `C:\SupplyChainIQ\data\processed\gold`. Select **Apply changes**, then **Refresh**. A path error on first opening can be resolved by updating this parameter and retrying. No database password is needed for the CSV project.
4. Verify the source on the first page. For the historical Olist run expect **R$13,221,498.11**, **96,478 orders**, **110,197 units** and **R$137.04** per order. The synthetic example has **844 orders** and **1,111 units**. Compare the correct run before changing slicers.
5. On **Demand Forecast**, the featured SKU is the product with the largest observed test volume among the selected-model rows. This choice is for display after evaluation and has no role in training. In the Olist run it is `3fbc0ef745950c7932d5f2a446189725`. Check its 14 future units and the separate cohort error for `moving_average` on `test`. On **Inventory Intelligence**, verify 3,890 suggested units for the unfiltered simulation.
6. Use **File → Save As** and choose Power BI Desktop report (`.pbix`) if you need a single-file local copy. Keep that copy private as it contains imported data. Retain the PBIP as the editable source.

The [web dashboard](https://shreenidhibalasubramanian.github.io/SupplyChainIQ/) presents a saved subset of API results independently of Power BI. The project tests inspect layout boundaries, interactions, field bindings, DAX references and source types. Desktop rendering and DAX evaluation require a refresh in Power BI.

## Model reference and optional manual rebuild

The remaining sections explain the design and how to rebuild or adapt it. The supplied PBIP already includes its queries, measures and pages. Skip to [reconciliation](#5-reconcile-before-presenting) after refreshing it.

## 1. Import one published run

Finish the pipeline first. Keep a demo run and an Olist run separate. Open a blank report in Power BI Desktop. Turn off automatic relationship detection and automatic date/time for the current file to prevent accidental paths. Use **one** option.

### A. PostgreSQL

1. Select **Get data → PostgreSQL database**. Enter the database host and port from your configuration, for example `127.0.0.1:5434`, then the database name. Select **Import**. The host address is for Desktop running on the same machine as the database.
2. Enter credentials through the connection dialog. Use a user with read access to the Gold schema. The embedded verification engine does not expose a server port. Use option B for that run.
3. In Navigator, select the Gold tables in the list below. Open **Transform data**. Rename each query to its unqualified table name, for example `fact_orders`. Do not duplicate datasets by also loading their aggregate views.
4. Confirm dates, numbers and logical flags against the checks below. Choose **Close & Apply**.

### B. Gold CSV files

1. Extract the Gold CSVs if necessary. Locate the folder containing `run_info.csv` and the other tables. The normal pipeline writes them under `data/processed/gold`. Select **Transform data → Manage parameters → New parameter**. Call the text parameter `GoldFolder` and enter the full directory path.
2. Make a **Blank query**. Open **Advanced Editor**, replace its contents with [Gold.pq](Gold.pq), select **Done** and name the function `Gold`. The loader accepts the listed table names, preserves IDs as text and converts PostgreSQL Boolean values and ISO dates.
3. For each name below create a blank query. In its formula bar enter `= Gold("dim_date")`, substituting the table name inside quotes. Rename the query to the same table name. Repeat for all 17 tables. Keep the helper function out of the model.
4. Confirm the preview has no conversion errors. Choose **Close & Apply**. Use **Refresh** after replacing the folder with a complete published run. If it moved, change only `GoldFolder`.

| Group | Tables |
| --- | --- |
| Context | `run_info`, `forecast_metrics` |
| Dimensions | `dim_date`, `dim_category`, `dim_product`, `dim_customer`, `dim_seller`, `dim_supplier` |
| Sales | `fact_orders`, `fact_order_items`, `fact_daily_demand`, `fact_monthly_demand`, `fact_purchase_demand` |
| Planning | `fact_forecast`, `fact_inventory_snapshot`, `fact_replenishment`, `fact_supplier_delivery` |

Check that product, order, customer and seller keys retain their original text. Keep ZIP prefixes as text to preserve leading zeroes. Purchase and calendar dates need the Date type. The CSV function keeps the audit timestamp as text to preserve the exported offset. Use fixed decimals for BRL amounts, whole numbers for physical units, decimal numbers for forecasts and stock thresholds, and True/False for `is_*` fields. Confirm one row in `run_info`. The source must be `olist` or `demo`.

## 2. Build the model

In Model view, create these **active, single-direction** relationships. The left side is unique and filters the tables on the right. Create a separate relationship for each listed target. Select one-to-many even when the current snapshot has only one record per product. Leave `run_info` and `forecast_metrics` disconnected. Do not join facts directly.

| One side | Many side |
| --- | --- |
| dim_category.category_id | dim_product.category_id |
| dim_product.product_id | fact_order_items.product_id, fact_daily_demand.product_id, fact_monthly_demand.product_id, fact_purchase_demand.product_id, fact_forecast.product_id, fact_inventory_snapshot.product_id, fact_replenishment.product_id |
| dim_customer.customer_id | fact_orders.customer_id, fact_order_items.customer_id |
| dim_seller.seller_id | fact_order_items.seller_id |
| dim_supplier.supplier_id | fact_supplier_delivery.supplier_id, fact_inventory_snapshot.supplier_id |
| dim_date.calendar_date | fact_orders.purchase_date, fact_order_items.purchase_date, fact_daily_demand.demand_date, fact_monthly_demand.month_start, fact_purchase_demand.demand_date, fact_forecast.forecast_date, fact_inventory_snapshot.snapshot_date, fact_replenishment.snapshot_date, fact_supplier_delivery.received_date |

Mark `dim_date` as the date table using `calendar_date`. Check the calendar extends over the forecast horizon. Use `dim_date[month_start]` formatted as **MMM yyyy** on month axes. Select the field itself instead of an automatic hierarchy. A monthly fact is keyed to the first day of a month. Use daily demand and a date axis for partially selected months.

## 3. Add measures and design settings

1. Open [measures.dax](measures.dax). Under **Modeling → New measure**, paste one named expression at a time in file order. A block starts with a measure name followed by an equals sign. All expressions can live under `run_info` for easier discovery. Leave the tables named as above. If the editor uses localized separators, convert argument commas to the separator chosen in your regional settings.
2. Format Revenue and Average order value as BRL with two decimals. Format all **rate** measures and Cohort WAPE as percentages with one decimal. WAPE is already a ratio. The SQL field `late_pct` is already on a 0 to 100 scale and is for comparison only. Keep MAE and RMSE to three decimals, safety stock and reorder points to two, and unit counts to zero. A blank can mean no denominator or insufficient history.
3. Choose **View → Themes → Browse for themes** and import [theme.json](theme.json). Set a 16:9 canvas (1280 × 720), background #F3F6F8, white visual backgrounds and 24 px margins. Use #122335 headings, #007F70 for observed sales, #506ACE for forecasts, #B73747 for critical stock, and #C3781E for warnings.
4. Reserve the top 72 px for the page title and a source card. Use **Data source** on pages 1–3 and **Planning source** on pages 4–5. Add a page navigator in the header. Use a row of four equal-width cards below the title and two chart columns below the cards. Put units in the title or axis label. Include values and descriptive labels so color is never the only signal. Keep slicers local to their intended pages.

## 4. Assemble the five pages

### 1 · Executive Overview

- **Cards** show Revenue, Orders, Units sold and Average order value. They use delivered product lines, with freight excluded. Distinct order counting prevents multi-item baskets from inflating order totals.
- **Line chart** uses month_start and Revenue. Include Orders and Units sold as tooltip measures so a spike can be checked against volume.
- **Horizontal bar chart** uses dim_category.category_name and Revenue. Sort high to low. **Matrix** uses dim_customer.state, Revenue, Orders, Average delivery days and Late orders rate. The last two measures are order-level and respond to customer and date filters only.
- **Slicers** use dim_date.calendar_date and dim_customer.state. Disable category-chart interactions with the delivery matrix using **Edit interactions**. A category filters item facts while delivery is measured once per order. Use this page to distinguish order growth from larger baskets.

### 2 · Product Analytics

- **Cards** show Units sold, Revenue, Orders and Delivered demand. With equal filters Delivered demand should match Units sold.
- Build **two tables** with dim_product.product_id, Product units and Revenue. Filter one to Volume rank ≤ 10 and sort units descending. Filter the other to Slow rank ≤ 10 and sort ascending. Ties are retained, so more than ten rows can appear. Zero-unit catalog entries remain visible.
- **Line chart** uses dim_date.calendar_date and Delivered demand. Select one product row to isolate its series. Days without sales may have blank points in this sparse fact. **Bar chart** compares Product units by dim_category.category_name.
- **Slicers** use category, product and purchase date. Avoid seller or region slicers on this page because the demand fact is already aggregated above those grains. Investigate launch date and availability before treating low volume as poor performance.

### 3 · Demand Forecast

- Use the **product slicer** on dim_product[Focus product] in the project. For a manual build without the display column use dim_product.product_id. Start with a product represented in validation and test. To identify one, temporarily make a table of fact_forecast.product_id filtered to split = test.
- **Cards** show Future units, Cohort MAE, Cohort RMSE and Cohort WAPE. Add single-select slicers on forecast_metrics.split and forecast_metrics.model with a default of test and the validation winner. The three scores refer to the full evaluation cohort. They remain constant when the selected SKU changes.
- **Line chart** uses calendar_date, Observed gross units and Future units. Display the last few historical months and the entire forecast horizon using the Report window measure filtered to 1. A relative filter based on today's date would hide historical data. These units include subsequent cancellations.
- **Backtest line chart** uses calendar_date, Backtest actual and Backtest prediction. Both measures retain the validation-selected model, so actual units are counted once. This visual covers validation and test. A fallback product can have future predictions and no holdout history.
- **Matrix** uses forecast_metrics.split and forecast_metrics.model with the three cohort scores and observations. Disable the two metric slicers on this matrix so all comparisons remain visible. A model with the lowest validation MAE may lose on test.

### 4 · Inventory Intelligence

- Use the **Planning source** card. **Cards** show Stock products, Critical products, Reorder soon and Buy units. Counts refer to one simulated snapshot.
- **Bar chart** uses fact_replenishment.stock_status and Stock products. Apply status colors. **Action matrix** uses dim_product.product_id, On hand, Position, Safety stock, Reorder point, Days remaining and Buy units. Add fact_replenishment.stock_status as a row group. Sort purchases descending. Add a copy of the matrix with Buy units > 0 to show purchase candidates only.
- **Slicers** use dim_category.category_name, dim_product.product_id and fact_replenishment.stock_status. Exclude supplier slicers here because supply assignments reside in the stock snapshot while the recommendation fact is keyed to product. Turn off totals for thresholds and days left. The action list is simulated decision support and does not place orders.

### 5 · Supplier Performance

- Keep **Planning source** visible. **Cards** show Receipts, Average lead days, Late receipts and Late receipts rate.
- **Clustered columns** use dim_supplier.supplier_name and the Planned lead days and Average lead days measures. **Bar chart** uses the same supplier axis and Late receipts rate. **Detail table** shows supplier, Receipts, both lead measures and Late receipts rate. Sort highest late rate first.
- **Slicers** use supplier and dim_date.calendar_date, now the receipt date. Compare promise reliability separately from speed. A fast vendor can miss a shorter promise frequently. These simulated vendors have no relationship to marketplace sellers.

## 5. Reconcile before presenting

Remove filters and compare the cards to a single run.

| Check | Expected reference |
| --- | --- |
| Revenue, orders, units, AOV | `SELECT * FROM gold.v_overview` or `GET /analytics/overview` |
| Monthly points | `gold.v_monthly_sales` or `GET /analytics/sales-trends?limit=200` |
| Product ranking | `gold.v_product_performance` with the same ordering and tie rules |
| Predicted units | Sum the chosen SKU's `split = 'future'` rows in `GET /forecast/{product_id}` |
| Cohort errors | Match one model and split in `gold.forecast_metrics` |
| Critical count and buy units | `status_counts.critical` and `total_reorder_units` in `GET /inventory/status` |
| Supplier lateness | Compare Late receipts rate × 100 to `gold.v_supplier_performance.late_pct` before formatting |

If revenue multiplies, remove fact-to-fact relationships. If historical lines disappear, check slicers and verify calendar types. If errors are blank, select exactly one evaluation row. If a date or ID imports incorrectly, fix it in the source query before creating joins. Save the verified report locally as a PBIX. The included browser dashboard is an independent rendering of the API.
