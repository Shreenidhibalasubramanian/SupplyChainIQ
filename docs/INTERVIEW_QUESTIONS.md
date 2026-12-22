## Chapter 14. Interview preparation

Use these 115 questions for an oral rehearsal. Cover the answer, explain the decision in your own words, and point to a relevant query, file or result. When a question asks how you *would* change the platform, describe a proposed improvement separately from what you actually ran. All numbers used for arithmetic exercises are illustrative.

### Beginner questions (30)

**1. What decision does SupplyChainIQ help someone make?**

A planner can investigate a product whose stock may run out before the next delivery. They can look up past sales, inspect the demand forecast and check the suggested purchase quantity. In this project the supply side is a simulation, so the recommendation demonstrates a decision rule. It does not authorize an order.

**2. What is the difference between an order and an order item?**

An order is one checkout. An item represents one unit bought in that checkout. If a buyer purchases two units of A and one of B together, the source has one order and three item rows. The order count is one, even when the checkout includes more than one seller.

**3. Which facts can you actually observe in Olist?**

The files contain purchase events, line prices, freight, sellers, payments, reviews and delivery milestones. They do not tell us how many items were on a warehouse shelf or which potential buyers left because a product was unavailable. Always identify which data came from a source file, which values were calculated and which were simulated.

**4. How do you follow a purchase back to a customer?**

Join items to orders on `order_id`, then orders to customers on `customer_id`. In Olist, `customer_unique_id` helps link the same shopper across orders. Counting distinct `customer_id` values alone can make repeat shoppers look like new people.

**5. Why distinguish a seller from a supplier?**

A seller appears on a marketplace item. A supplier would replenish our stock. One real company could play both roles, but these files do not establish that relationship. SupplyChainIQ keeps the seller dimension separate from simulated supplier records.

**6. What is a Python variable, and why do types matter here?**

A variable names a value. A product ID is text, a unit count is an integer, and a condition such as `is_simulated` is a Boolean. A code like `"01234"` can lose its leading zero when read as an integer. Pick types according to meaning, even for values that look numeric.

**7. When would you choose a list, a tuple or a dictionary?**

Use a list to collect product IDs, a tuple such as `(order_id, order_item_id)` to represent a fixed pair, and a dictionary to associate names with values. For example, the forecasting function returns named tables, so the caller can retrieve `results["fact_forecast"]` without memorizing a position.

**8. Why split the program into functions and modules?**

A function takes inputs and performs a defined task. A module groups related functions in a file. Here `src/forecasting.py` estimates demand and `src/inventory.py` computes planning decisions. You can test how the inventory rule handles a lead time of seven days without training another model.

**9. What is a DataFrame?**

A Pandas DataFrame is a table in Python with named columns. For example, the demand input has a product ID, a date and a unit count. `daily.head()` previews records, `daily.dtypes` checks column types and `daily["units"].sum()` gives a total you can reconcile with SQL.

**10. Why use NumPy alongside Pandas?**

Pandas helps organize and join named columns. NumPy performs calculations on arrays of numbers. For actual units `[2, 0]` and predictions `[1, 1]`, `np.abs(np.array([2, 0]) - np.array([1, 1])).mean()` gives an average error of one unit. Pair up dates correctly before subtracting.

**11. What happens in ETL?**

Extract reads the CSVs, transform parses and checks the records, and load puts the results where people can query them. For example, a purchase timestamp arrives as text. Once validated and converted to a date, it can contribute to the daily demand for its product.

**12. What are Bronze, Silver and Gold for?**

Bronze keeps the incoming record close to its original form. Silver standardizes and validates fields. Gold puts them into business-ready facts and dimensions. If a category disappears from a report, compare that product across the three layers to find when the value changed.

**13. Is every empty field a mistake?**

No. A canceled order may have no delivery date. A missing product key on a sold item is a different problem because that row cannot be assigned reliably. Decide whether absence is expected for the business event before filling or excluding it. A made-up delivery date corrupts delivery statistics.

**14. What is PostgreSQL?**

It is a relational database that stores structured tables and runs SQL. It can enforce rules when data is written and serve consistent results to different readers. For example, the API can query product totals without reading and grouping every raw CSV for each request.

**15. What is the grain of a table?**

Grain means what one row represents. In `fact_daily_demand` it is a product on a demand date. Two products purchased on one day need two rows. If someone asks for total monthly units, sum units across the relevant rows. Counting those rows would count product-days.

**16. How do primary and foreign keys work together?**

A primary key uniquely identifies a row. A foreign key requires an associated value to exist in the referenced table. A product may appear once in the product dimension and many times in daily demand. The reference keeps an unknown product from silently entering reports.

**17. Why call the model a star schema?**

Picture a fact table at the center with product, customer, seller and date details around it. A fact captures measurements or events. A dimension describes how to group them. The platform has multiple facts, so reuse common dimensions to compare related measures without multiplying detail rows.

**18. How should I explain average order value?**

Divide merchandise revenue by distinct qualifying orders. If two orders contribute 90 and 30 Brazilian reais, average order value is 60 reais. Counting three item lines as three orders would give 40. When there are no qualifying orders, the average is undefined.

**19. What is a demand time series?**

It is a sequence of values indexed by time, such as a product's units per calendar day. The order of the values matters because a forecast can only use information available up to its starting point. Confirm that consecutive entries really are consecutive days before computing a seven-day lag.

**20. What is a baseline forecast?**

A baseline is a simple prediction used as a reference. A moving average of daily requested units of 2, 4 and 3 would predict 3 units. A more complex model earns its place only if its errors and operational costs justify using it on the same prediction task.

**21. How does a seasonal naïve model work?**

It repeats the observation from a previous season. For a weekly pattern, next Monday takes the value from the last observed Monday. A holiday spike can make this misleading. For a forecast longer than a week, do not reach into the future to find the previous Monday's actual requests.

**22. How is forecast error different from bias?**

Error for a date compares predicted and actual units. Signed errors show direction. For example, an overprediction by two and an underprediction by two cancel in the mean signed error. Mean absolute error is still two units, so a low average bias can hide inaccurate predictions.

**23. What does lead time mean?**

It measures how long replenishment takes from placing a purchase order until receipt. Seven days of lead time at three units per day means we expect to sell 21 units while waiting. The marketplace's customer delivery interval answers a different question.

**24. Why hold safety stock?**

Demand changes from day to day. A buffer reduces the chance of running out while replenishment is in transit. A larger buffer can improve service but ties up cash. The planning formula uses demand variability, lead time and a configurable service factor.

**25. What is the reorder point?**

It is a threshold for deciding when to act. With 21 units of expected demand during lead time and five units of buffer, the threshold is 26. The order quantity is a separate calculation that depends on the target level and inventory already available or due.

**26. What is an API?**

An application programming interface lets programs request information using a defined contract. A dashboard can request `GET /forecast/{product_id}` with an actual product identifier and receive structured JSON. The caller does not need to know how the model is trained.

**27. What do FastAPI and Pydantic each do?**

FastAPI matches an HTTP request to a Python function and produces a response. Pydantic describes and validates data types and constraints. For example, a nonnumeric value in an integer page-size field should trigger a validation response before a database query runs.

**28. What is a measure in Power BI?**

A measure is a formula evaluated for the current filters. A revenue card for one category should recalculate when the category slicer changes. In DAX, calculate average order value by dividing the filtered revenue by the filtered distinct order count. Averaging a column of category averages weights categories incorrectly.

**29. What is a Pytest fixture?**

A fixture is reusable setup for tests. A small input table with known sales lets you calculate the expected result by hand. Pytest supplies it to the tests that ask for it. This makes failures easier to explain and avoids depending on a large data download for every check.

**30. Why use Docker Compose?**

The API needs a Python runtime and a reachable database. Compose describes how the services start, find each other and use configuration. When they run in separate containers, `localhost` inside the API refers to the API container itself. Use the database service name for the internal connection.

### Intermediate questions (30)

**1. How would you check an Olist download before running the transformations?**

List the expected files and compare each header with the columns used by the loader. Read a few rows to check delimiters, timestamps and identifiers, then validate the full file for type and key errors. A preview of ten rows cannot detect an invalid price at row 50,000. Keep the file name and row counts with the run evidence.

**2. Why can removing duplicates destroy valid sales?**

Two units of one product can have the same order, product, seller and price. Their different `order_item_id` values distinguish the units. Test uniqueness on the pair `(order_id, order_item_id)`. If two rows share a key but disagree on price, investigate the conflict before choosing a value.

**3. How can Pandas catch an accidental many-to-many join?**

For order information attached to item lines, use `items.merge(orders, on="order_id", how="left", validate="many_to_one", indicator=True)`. The validation rejects duplicate order keys on the right. Check `_merge` for left-only rows as well. A valid many-to-one relationship can still leave an item without a matching order.

**4. What is the danger in coercing invalid timestamps?**

`pd.to_datetime(values, errors="coerce")` converts malformed strings to `NaT`. Compare the converted values with the original nonblank inputs to count conversion failures separately from missing dates. Otherwise a malformed delivery time can quietly disappear from a mean and make the service KPI look better.

**5. Why aggregate payments before joining them to order items?**

Suppose an order has two items and three payment entries. Joining both tables on order ID yields six rows. Summing line prices now counts each item three times. Calculate the item total and the payment total separately by order, then compare them at one row per order. Remember that payment totals can include freight.

**6. Which orders count toward revenue, and when is that revenue grouped?**

The project uses the item prices of delivered orders and assigns them to purchase dates. A checkout in March delivered in April contributes to March's sales. This is a retrospective merchandise-sales measure. It is unsuitable for answering when money settled or how much profit the company retained.

**7. What does an idempotent data load guarantee?**

Given the same input and settings, a rerun should preserve the same business results. Run the pipeline twice and compare key sets, sums, distributions and duplicate counts. A changing load timestamp is expected. Comparing total row counts alone misses one missing row being replaced by an unrelated extra row.

**8. Why have an order fact as well as an item fact?**

Use `gold.fact_orders` for counts and delivery statistics and `gold.fact_order_items` for products and sellers. A late order containing ten items should count once in an order-level late rate. Computing the rate on item rows gives that order ten votes.

**9. What is a CTE, and how could it help a sales report?**

A common table expression names a query step with `WITH`. First aggregate line units by seller and month. Then rank those sellers inside each month. The second step now sees exactly one row per seller-month, which makes the ranking easier to reason about and test.

**10. How does a window function differ from GROUP BY?**

`GROUP BY` collapses detail to one result per group. `SUM(revenue) OVER (PARTITION BY category_name)` repeats a category total alongside each product row. Divide the product value by that total to calculate a share. Do not sum the repeated category total again.

**11. What would an index on product and date speed up?**

A B-tree beginning with `product_id` followed by `demand_date` can narrow a lookup for one product over a date range. It may add little to a report that scans the entire history. Check existing primary-key indexes first and measure the actual query plan. Extra indexes consume storage and slow writes.

**12. Why keep daily and monthly demand tables?**

The delivered daily table supports inventory variability and short-term investigation. The separate gross purchase table provides forecasting lags. The monthly table saves repeated grouping for longer trends. Pick a product and month, sum daily units, and compare the result with `gold.fact_monthly_demand`. A partial month should be labeled before making a growth claim.

**13. How do you identify slow-moving products fairly?**

Start with a fixed recent window and a distinct product list. Left join the sales in that window so products with zero sales remain visible. Add age since first sale and flag products with unknown sales history. A new product with two selling days has had less opportunity to sell than an established product.

**14. How do you construct the forecasting calendar?**

Start with the product's first recorded purchase attempt. Fill missing dates through the cutoff with zero observed units. If four units were requested on Monday and none on Tuesday, the two-day average is two. Removing Tuesday doubles it. A zero can still hide an unavailable product.

**15. Which information belongs in a lagged feature?**

For a forecast made before day t, lag 1 uses the value at t minus one and lag 7 uses the value one week earlier. A seven-day rolling mean uses days t minus seven through t minus one. In Pandas, compute `series.shift(1).rolling(7).mean()` separately for each ordered product series to exclude the target.

**16. How do the training, validation and test periods differ?**

With a 14-day horizon and 100 days of history, days 1 to 72 form the initial training window. Compare candidates on days 73 to 86, choose the method, refit with observations through day 86 and evaluate days 87 to 100. Only after scoring should the final fit include day 100 for future planning.

**17. Which products enter the model comparison?**

The comparison targets up to 50 leading products by training-period units after applying the minimum history requirement of 56 days. The cutoff is before both evaluation windows. Choosing the leaders using all purchase attempts would give the evaluation a glimpse of future popularity. The resulting scores describe this cohort.

**18. What is a pooled Random Forest?**

A decision tree learns rules that split training examples into groups with similar target values. A Random Forest averages predictions from many randomized trees. Pooling lets the forest learn across products through features such as lagged unit requests, rolling means, weekday and month. A product with unusual behavior may still be poorly represented.

**19. How do you forecast tomorrow and the day after without leakage?**

Predict tomorrow from known history, append that prediction to a temporary history, then form the next day's lag features. Continue through the horizon. This recursive procedure reproduces what was known at the forecast origin. Early errors can influence later predictions, so check performance by horizon day as well as overall.

**20. How do MAE, RMSE and WAPE compare numerically?**

For actual units of 2 and 6 and predictions of 1 and 9, absolute errors are 1 and 3. MAE is 2 units. RMSE is √((1² + 3²) / 2), about 2.24 units, and is more sensitive to the larger miss. WAPE is (1 + 3) / (2 + 6), or 50%. With zero total actual demand, report WAPE as undefined.

**21. Why select the forecast by validation MAE?**

It expresses a typical absolute miss in units, which a planner can understand. Use the same product-days for all candidates. Choosing based on the test score would use the test set for tuning. A winner on validation can legitimately lose on test, and that outcome belongs in the report.

**22. How does a product outside the comparison cohort get a forecast?**

A product with purchase attempts can use the trailing 28-day average, shortened if the history is newer. A product with no recorded purchase attempts has no basis for that estimate. Distinguish the fallback from the evaluated models when discussing coverage and error. The model comparison does not certify every product.

**23. How are average daily demand and its variation estimated?**

For inventory, start with the first purchase that eventually resulted in delivery, restrict to the last 90 days and include intervening days with no delivered sales. Divide total units by observed days. Sample standard deviation measures spread around that mean. The inventory rule requires at least 28 observed days before it can support a normal planning decision.

**24. Can you compute safety stock and a reorder point by hand?**

With daily demand averaging four units, daily standard deviation of two, a nine-day lead time and Z of 1.65, the buffer is 1.65 × 2 × √9 = 9.9 units. The unrounded threshold is 4 × 9 + 9.9 = 45.9 units. Keep the estimates precise until the policy calls for a whole-unit decision.

**25. What is inventory position, and why is it useful?**

Start with on-hand units, add units on order and subtract backorders. With 20 on hand, 15 due and 5 owed, position is 30. Ignoring the incoming order could lead to a duplicate purchase. Its arrival date still matters because a truck due next month cannot satisfy today's customer.

**26. How does a forecast influence the suggested order quantity?**

The target covers lead time plus a seven-day review period and includes safety stock. The daily rate is the larger of recent average delivered sales and forecast gross purchase units divided by forecast days. If those rates are four and five, lead time is nine and the buffer is 9.9, the target is 89.9. When a reorder is triggered at position 30, the gap rounds up to 60 units.

**27. How do you measure supplier punctuality?**

Compare each simulated receipt date with its promised date. Divide late receipts by eligible deliveries for the same supplier. Report the count alongside the percentage. A supplier with one late arrival in two deliveries carries much greater uncertainty than one with 50 in 100, even though both rates are 50%.

**28. Why validate both API parameters and database queries?**

A request for a negative page size should fail at the HTTP boundary. SQL values must still be passed as bound parameters, for example `cur.execute("SELECT * FROM gold.dim_product WHERE product_id = %s", (pid,))`. The comma creates a one-element tuple. Keep sort expressions restricted to supported choices.

**29. What is filter context in Power BI?**

The active slicers, chart categories and relationships determine which rows a measure sees. Selecting one product should narrow its demand and forecast. A precomputed score for all products cannot become a product-level metric just because the user clicked a product. Recalculate from matching evaluation rows or label it as a cohort score.

**30. How do unit tests, integration tests and Ruff complement each other?**

A unit test can verify a known reorder quantity. An integration test can load a small fixture into PostgreSQL and check an API response against SQL. Ruff finds selected code and style issues before runtime. Passing a linter cannot tell you whether the forecast saw its target or a join doubled sales.

### Advanced questions (20)

**1. Is a chronological split enough to prove the forecast was possible in real time?**

No. A buyer may purchase on Monday, and only on Friday can we verify delivery. A Wednesday forecast should not know Friday's outcome. SupplyChainIQ forecasts gross item requests from `gold.fact_purchase_demand`, including purchases later canceled. It avoids filtering history on future delivery status. A live implementation would also need arrival timestamps to reconstruct exactly when each event became available.

**2. How can the end of the dataset mislead a planner?**

Orders placed close to the data extract have less time to be delivered. Filtering to delivered orders can therefore create an artificial fall in the last few days. This is called right censoring. Compare the delivered share by purchase week and the historical distribution of delivery delays. Rerun a sensitivity analysis with an earlier maturity cutoff before interpreting the tail as falling customer demand.

**3. Why separate cohort selection, fitting and model selection?**

They use different information. `_cohort()` in `src/forecasting.py` ranks eligible products using only data through the first training cutoff. `_predict()` fits from past observations available at each origin. `forecast()` chooses a single cohort winner on validation MAE, then reports test results. A product chosen because it boomed in the test window would bias the sample even if all its lag features were correct.

**4. How would you test for leakage without reading every feature calculation?**

Choose a fixed cutoff and run two copies with the same history through training. Change the gross requested unit counts in the test period of the second copy. Compare validation and test predictions by product, date and model. They should match, though test actuals and metrics can change. Future predictions can also change because the final refit has now observed the edited values. This test catches accidental use of the holdout while allowing legitimate refitting.

**5. Why does the forest look back 180 days while the cohort ranks a longer history?**

Cohort membership uses cumulative eligible training requests. Each fit uses a bounded trailing panel, so memory and training time stay manageable and recent behavior gets more weight. Only windows with enough history since the first observed request qualify as training examples. The tradeoff is that a former bestseller can enter the cohort despite few recent requests, and yearly patterns are hard to learn from 180 days. Compare alternative windows using validation origins.

**6. Which model settings influence variance and reproducibility?**

The forest uses 60 trees, depth at most 10, and at least five samples per leaf. Averaging reduces the effect of a single erratic tree. Depth and leaf-size limits discourage very narrow rules. `random_state=42` fixes the pseudorandom choices. A seed alone cannot reproduce a changing input file, package version, cutoff or feature definition. Preserve those values alongside scores.

**7. What would a stronger evaluation design look like?**

Use several forecast origins across normal and seasonal periods. At each origin, rebuild features and eligible products using only information then available, predict the same horizon and save errors by horizon day and product. Choose settings on those earlier folds, then reserve a final untouched period. Report the variation between folds. Several overlapping horizons can share dates, so do not present their errors as independent observations.

**8. Why can a lower MAE fail to improve replenishment?**

A model that predicts zero for slow movers can obtain a small MAE on many quiet days yet miss rare expensive spikes. A shortage and an excess unit can have different costs. Backtest the complete ordering policy under identical simulated lead times and starting stock. Compare unmet demand, average inventory, order frequency and modeled cost. Clearly label the exercise as a simulation because Olist has no actual stockout ledger.

**9. How would you handle intermittent demand more carefully?**

Measure the fraction of zero days, the interval between requests and the size of positive purchases. Compare the current baselines with an intermittent-demand method that estimates timing and size separately. Evaluate the cumulative units over lead time and the resulting service impact. Before changing the model, investigate whether the zeros are caused by unavailable inventory, discontinuation or interrupted ingestion.

**10. Can I calculate the total WAPE by averaging one WAPE per product?**

No. Sum absolute errors across the chosen product-days and divide by their total absolute actual units. For products with actual totals of 100 and 1 and absolute errors of 10 and 1, the pooled WAPE is 11/101, about 10.9%. Averaging their percentages gives 55%. Also preserve errors on zero-sales products in the pooled numerator even though their individual WAPE is undefined.

**11. Where does the square root of lead time come from?**

With independent daily demands of common variance σ² and a fixed lead time of L days, the variance of their sum is L × σ². Taking the square root gives σ × √L. Positive correlation between successive days adds covariance, so the simple rule may understate the buffer. Compare the actual spread of historical L-day totals with the formula before applying it to strongly seasonal products.

**12. Does Z = 1.65 guarantee a 95% fill rate?**

No. Under a normal approximation with a stable demand distribution and fixed lead time, 1.65 corresponds roughly to the one-sided 95th percentile. This targets the chance of avoiding a shortage over a replenishment cycle. Fill rate measures the fraction of requested units actually fulfilled. Those are different service measures, especially for rare large orders. Neither is verified by simulated stock alone.

**13. How would uncertain supplier lead time change safety stock?**

If daily demand is independent and identically distributed and lead time is independent of demand, lead-time demand variance is approximately E[L] × Var(D) + E[D]² × Var(L). The second term accounts for extra waiting-time variation. First estimate it from trustworthy supplier receipts. If peak demand also delays shipments, simulate the joint distribution. The implemented inventory rule uses fixed lead time, so present this as an extension.

**14. Why might the replenishment target over-order?**

The policy uses the larger of recent delivered sales and forecast gross requests per day. This can delay reducing stock after a promotion. Frequent cancellations may also make gross requests systematically larger than fulfilled demand. Using one daily rate also smooths away timing when demand peaks before the next receipt. Compare the current rule with a dated demand-and-receipt schedule, including pack sizes, cash limits and minimum order quantities.

**15. Which measures can you sum across time safely?**

Sales units are flows, so summing nonoverlapping daily intervals makes sense. A stock snapshot is a level. Ten units recorded on both Monday and Tuesday do not equal 20 units available Tuesday evening. Use a chosen snapshot date for a stock total. Distinct orders across categories are also nonadditive because one checkout can include several categories.

**16. How could a category correction alter historical reports?**

If all prior items join to today's product category, a category correction can move old revenue between groups. This may be desirable for restating history. If the business needs the category at the time of sale, add dated product versions with a surrogate key and nonoverlapping effective intervals. Resolve each item to exactly one version and test both boundaries when a new version starts.

**17. How would you publish a large refresh without showing readers half a run?**

Build the next version away from active readers, check row counts and relationships, then expose the consistent set in a short database transaction. A transaction makes changes visible together at commit and allows rollback on error. Keep external CSV exports in a versioned location and publish their manifest after validation. A PostgreSQL rollback cannot undo a file already written to disk.

**18. How would you investigate a slow product endpoint?**

Measure total request time, database execution time and returned row count separately. Examine the matching read query with `EXPLAIN (ANALYZE, BUFFERS)` on a safe test database. Compare estimated rows with actual rows and look for repeated scans, sorts or joins on too many records. Narrow the date range or improve an index only after measuring. Check the same query again on both common and rare products.

**19. How do you avoid ambiguous filters in a report with multiple facts?**

Use shared dimensions with one-to-many filters directed toward each relevant fact. Do not join forecast detail directly to item rows on product alone. One product might have 40 orders and 14 prediction dates, creating 560 pairs. Decide which date means a purchase, forecast or snapshot. Use separate date roles where independent slicers are needed and verify subtotals for a single product before publishing.

**20. How would you decide whether this project is ready for operational use?**

Separate technical verification from business approval. A successful load, SQL reconciliation, endpoint tests and measured forecast errors establish technical evidence. Operational use also requires verified stock balances, real replenishment history, access controls, monitoring, recovery procedures and a planner reviewing recommendations. Trial the policy alongside current decisions before allowing any automated purchasing.

### Real-world scenarios (20)

**1. You have an interview tomorrow and no copy of Olist. How do you demonstrate the system?**

Configure a separate project database, run `python -m src.pipeline --demo` from the repository root and check the returned source on `GET /health`. Explain that the demonstration uses synthetic sales and simulated supply records. Demonstrate one product, one forecast and a recommendation. Reserve claims about Olist volumes or accuracy for a verified run of `python -m src.pipeline` with the original files.

**2. A stakeholder says the database reports twice the revenue in a spreadsheet. Where do you start?**

Agree on dates, order statuses, currency and freight. Take one disputed order and compare its raw item prices with `gold.fact_order_items` and `gold.fact_orders`. Check the number of rows before and after each spreadsheet merge. Multiple payments, reviews or coordinates per join key can duplicate sales. Reconcile from a single order to a day and then to the full interval.

**3. The same product appears twice in one order. Should you delete a row?**

Inspect `order_item_id` and compare the two source records. Distinct item numbers represent separate purchased units even when the seller and price agree. If the order and item numbers match, check for repeated file ingestion or conflicting records. Preserve the raw evidence and add a test covering both cases before changing the cleaning rule.

**4. Joining coordinates to customers increases the number of orders. What happened?**

Several geolocation records can share one ZIP prefix. A direct join can produce several copies of the same customer and every related order. For a rough map, first construct one reviewed representative location per prefix, for example median latitude and longitude after validation. Then compare distinct and total orders before and after the join. State-level sales can use the customer state directly.

**5. A manager claims the latest month is the worst ever. How do you check?**

Read `gold.run_info.as_of`, inspect dates with `GET /analytics/sales-trends?grain=day` and compare equal spans of each month. Separate incomplete days from real zeros. Investigate delivery maturity near the cutoff and compare weekdays on a like-for-like basis. A partial period can justify a warning on the chart even when the current total is correct.

**6. The top seller by revenue is missing from the list of top products. Is that a bug?**

First separate seller and product identifiers. A seller can earn substantial revenue across many products. The overview orders sellers by revenue, while product performance defaults to units. Compare `GET /analytics/product-performance?sort=revenue` with the seller's item totals. A high-priced product can outrank a volume leader in revenue with fewer units sold.

**7. The test period favors the moving average over the selected model. What do you report?**

Show both validation and test scores for all three candidates and explain the selection rule. Keep the originally selected method identified for this run. Inspect unusual days, product-level errors and stability across earlier windows. A simpler model may be preferable for the next version, but evaluating that revised choice fairly needs a new untouched time period.

**8. A new product has forecasts but no reorder quantity. How is that possible?**

The fallback can estimate gross demand from a short history of purchase attempts. The inventory engine needs at least 28 calendar days since the first sale that resulted in delivery, plus usable inputs. Look up `observed_days`, `lead_time_days` and `forecast_units` in the status response. A null quantity with `insufficient_data` means the recommendation is withheld. A zero quantity means a valid calculation found no additional purchase needed under the policy.

**9. A product sold nothing for 90 days. Is it out of stock?**

The observations cannot establish that. Check whether it ever sold, whether the feed is complete and whether it is still listed. With an established product and zero recent demand, `days_remaining` is undefined because dividing by zero has no practical meaning. Obtain verified balances or listing availability before describing any lost sales.

**10. The forecast shows fractional units. Should the API round every day?**

Keep the expected values for aggregation. A forecast of 0.3 units per day implies 4.2 units over 14 days. Rounding each day to zero loses that expectation. The recommendation function applies `math.ceil` to an actionable target gap, where a physical quantity is needed. A future packaging rule could round purchases to a case multiple.

**11. A product has no units on hand but is marked healthy. How can this happen?**

The classification uses inventory position. With enough incoming units and no backorders, position can exceed the reorder point even though the shelf is empty. Inspect `on_hand`, `on_order`, `backorders` and days of cover. A useful extension would track an immediate availability alert beside the replenishment status and use the incoming shipment's expected date.

**12. Two planners disagree over the meaning of critical stock. How would you settle it?**

Walk through `recommend()` in `src/inventory.py`. With valid inputs, daily demand of four and lead time of five, expected lead-time demand is 20. A position of 19 is critical. At 20, the item is in the reorder-soon band because the critical comparison is strict and the trigger includes safety stock. The rule also marks nonpositive position critical when the planning rate is positive.

**13. A buyer asks why an expensive SKU is flagged as excess. What do you show?**

Calculate the target using the larger daily rate, the lead time plus seven review days, and the buffer. Compare position with twice that target. For a target of 24, a position of 48 alone does not pass the strict excess threshold, while 49 does. Unit cost is absent from the rule. A value-based prioritization needs trustworthy unit cost and carrying-cost data.

**14. A supplier's late percentage jumps sharply. Can you advise canceling the contract?**

No. The six simulated suppliers each have 12 synthetic receipts. One additional late receipt changes that supplier's rate by about 8.33 percentage points. Show the planned versus observed lead time and receipt count as an exercise. A real contract review requires actual receipts, contractual promises, business impact, order mix and a longer observation period.

**15. The forecast chart displays three times the expected historical requests. What should you inspect?**

Evaluation dates have one row per model, with the same actual value repeated. For a single comparison, filter to one model or `is_selected`. For a chart with three prediction lines and one actual line, derive the actual once per product-day. Use `gold.fact_purchase_demand` with gaps filled or a deduplicated evaluation series. Never add validation or test predictions to future demand.

**16. A Power BI card shows 2,500% where the API shows 25. What is wrong?**

Check the unit of the field before formatting. `late_pct` is already on a 0 to 100 scale, so divide it by 100 before applying a percentage format, or display it as a numeric percentage-point value. `wape` is stored as a ratio and can use percentage formatting directly. Compare one known numerator and denominator after the change.

**17. The inventory API returns 25 rows but reports hundreds of matches. Is it dropping products?**

Compare `limit`, `offset`, `total` and the length of `items`. Twenty-five is the default page size. Request `/inventory/status?limit=25&offset=25` for the next page. Group counts and recommended units describe all matching rows. Do not sum those repeated totals over pages. Compare the run metadata across requests if the warehouse may refresh mid-export.

**18. A client reports 422, 404 and 503 responses. How do you diagnose each?**

Reproduce the calls against a configured API. An invalid limit such as `/products?limit=0` is a validation problem (422). A missing product on the forecast route returns 404. A 503 indicates the API cannot use the warehouse or its run information. Check `/health`, the pipeline result and the connection settings before repeating the request. Avoid logging a connection string with credentials.

**19. The API works on the laptop but fails inside Compose. What do you check?**

Run `docker compose ps` and inspect `docker compose logs db api` locally. Confirm that the API uses hostname `db` and the database's internal port. A healthy PostgreSQL server can still be empty. Check whether the pipeline service finished and whether `gold.run_info` is present. Avoid deleting the data volume as a first troubleshooting step.

**20. A recruiter asks for proof of one recommendation. What would you present?**

Choose one product from `/inventory/recommendations`, note its source and snapshot date, and retrieve its forecast. Sum selected future rows, verify the recent calendar-day mean, then calculate the buffer, position, trigger and target on paper. Compare the rounded quantity with the API. Explain which inputs are simulated and which operational records you would request before a buyer could rely on the result.

### SQL interview questions (15)

Use PostgreSQL against a loaded SupplyChainIQ database. These are read-only exercises. Each query stands alone. Before running one, predict what a single output row represents. An empty set can mean that an integrity check found no exceptions.

**1. How do you calculate revenue, orders, units and average order value from item lines?**

```sql
SELECT SUM(price) AS revenue_brl,
       COUNT(DISTINCT order_id) AS orders,
       COUNT(*) AS units,
       SUM(price)::numeric / NULLIF(COUNT(DISTINCT order_id), 0) AS aov_brl
FROM gold.fact_order_items;
```

The item fact already contains qualifying sales. One line is one unit. Distinct checkout IDs give the denominator for AOV. `NULLIF` prevents division by zero. Compare this row with `gold.v_overview`, which rounds AOV to cents. Adding freight would change the revenue definition.

**2. Which orders disagree with their item totals?**

```sql
WITH lines AS (
    SELECT order_id, COUNT(*) AS n, SUM(price) AS amount
    FROM gold.fact_order_items
    GROUP BY order_id
)
SELECT COALESCE(o.order_id, l.order_id) AS order_id,
       o.units, l.n, o.revenue, l.amount
FROM gold.fact_orders AS o
FULL JOIN lines AS l ON l.order_id = o.order_id
WHERE o.order_id IS NULL OR l.order_id IS NULL
   OR o.units IS DISTINCT FROM l.n
   OR ROUND(o.revenue::numeric, 2) IS DISTINCT FROM ROUND(l.amount::numeric, 2);
```

Aggregate first, then compare at order grain. A full join preserves missing orders on either side. `IS DISTINCT FROM` handles a null on one side explicitly. Currency is compared at cent precision. Investigate every returned row before trusting the dashboard.

**3. Which customer states have the most late deliveries?**

```sql
SELECT c.state,
       COUNT(o.is_late) AS assessed,
       COUNT(*) FILTER (WHERE o.is_late) AS late_orders,
       100.0 * COUNT(*) FILTER (WHERE o.is_late)
         / NULLIF(COUNT(o.is_late), 0) AS late_pct,
       AVG(o.delivery_days) AS mean_days
FROM gold.fact_orders AS o
JOIN gold.dim_customer AS c USING (customer_id)
GROUP BY c.state
ORDER BY late_orders DESC, c.state;
```

This ranks by late count. To measure risk per assessed order, inspect the percentage and its denominator together. Counting a Boolean column counts both true and false values but excludes unknowns. The customer state describes the destination side.

**4. What share of merchandise revenue comes from each of the top ten sellers?**

```sql
WITH by_seller AS (
    SELECT seller_id, SUM(price) AS revenue
    FROM gold.fact_order_items
    GROUP BY seller_id
)
SELECT seller_id, revenue,
       100.0 * revenue / NULLIF(SUM(revenue) OVER (), 0) AS share_pct
FROM by_seller
ORDER BY revenue DESC, seller_id
LIMIT 10;
```

The unpartitioned window adds revenue across all grouped sellers before the outer limit. Moving the limit into the CTE would change the denominator to the ten selected sellers. Secondary ordering by ID keeps the output repeatable for ties.

**5. How do you return the three highest unit-sales ranks in each category, including ties?**

```sql
WITH ranked AS (
    SELECT category_name, product_id, units,
           DENSE_RANK() OVER (
               PARTITION BY category_name ORDER BY units DESC
           ) AS unit_rank
    FROM gold.v_product_performance
    WHERE units > 0
)
SELECT category_name, product_id, units, unit_rank
FROM ranked
WHERE unit_rank <= 3
ORDER BY category_name, unit_rank, product_id;
```

`DENSE_RANK` gives equal unit totals equal rank with no skipped rank afterward. More than three products may qualify. If the requirement is exactly three rows per category when available, use `ROW_NUMBER` and include product ID as a tiebreaker inside the window.

**6. Which products had no recorded sales in the final 30 calendar days?**

```sql
SELECT p.product_id, p.category_name
FROM gold.dim_product AS p
CROSS JOIN gold.run_info AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM gold.fact_daily_demand AS d
    WHERE d.product_id = p.product_id
      AND d.demand_date BETWEEN r.as_of - 29 AND r.as_of
      AND d.units > 0
)
ORDER BY p.product_id;
```

`run_info` supplies the published cutoff. The inclusive interval starts 29 days earlier. Starting with the catalog retains products that never sold. This identifies a review list. It does not prove that the SKUs were listed or in stock for the whole interval.

**7. How do you calculate month-on-month revenue growth without skipping quiet months?**

```sql
WITH months AS (
    SELECT DISTINCT month_start
    FROM gold.dim_date
    WHERE calendar_date BETWEEN
          (SELECT MIN(purchase_date) FROM gold.fact_orders)
          AND (SELECT as_of FROM gold.run_info)
), totals AS (
    SELECT m.month_start, COALESCE(s.revenue, 0) AS revenue
    FROM months AS m
    LEFT JOIN gold.v_monthly_sales AS s USING (month_start)
), compared AS (
    SELECT month_start, revenue,
           LAG(revenue) OVER (ORDER BY month_start) AS previous
    FROM totals
)
SELECT month_start, revenue, previous,
       100.0 * (revenue - previous) / NULLIF(previous, 0) AS growth_pct
FROM compared
ORDER BY month_start;
```

The calendar keeps one row for every month. `LAG` reads the previous row. Without the calendar it could jump over a missing month. The first month and zero denominators yield undefined growth. This exercise assumes absent months had zero sales. The published `gold.v_growth` view is more conservative and leaves growth after a missing month undefined. Its result is a ratio, so multiply by 100 for percentage points.

**8. How would you build a leakage-free seven-day mean in SQL for one product?**

```sql
WITH sample AS (
    SELECT product_id, MIN(demand_date) AS first_day
    FROM gold.fact_purchase_demand
    GROUP BY product_id
    ORDER BY SUM(units) DESC, product_id
    LIMIT 1
), series AS (
    SELECT p.product_id, c.calendar_date, COALESCE(d.units, 0) AS units
    FROM sample AS p
    JOIN gold.dim_date AS c
      ON c.calendar_date BETWEEN p.first_day AND (SELECT as_of FROM gold.run_info)
    LEFT JOIN gold.fact_purchase_demand AS d
      ON d.product_id = p.product_id AND d.demand_date = c.calendar_date
)
SELECT product_id, calendar_date, units,
       CASE WHEN COUNT(*) OVER prior_week = 7
            THEN AVG(units) OVER prior_week END AS lagged_mean
FROM series
WINDOW prior_week AS (
    PARTITION BY product_id ORDER BY calendar_date
    ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
)
ORDER BY calendar_date;
```

The window ends yesterday. The first seven dates lack a full prior week, so their feature stays null. This example picks a busy product for inspection. When selecting products for a real backtest, restrict the sample selection to the training period too.

**9. How do you recalculate all three test metrics from individual predictions?**

```sql
WITH errors AS (
    SELECT model, actual_units, predicted_units - actual_units AS error
    FROM gold.fact_forecast
    WHERE split = 'test' AND actual_units IS NOT NULL
)
SELECT model, COUNT(*) AS observations,
       AVG(ABS(error)) AS mae,
       SQRT(AVG(error * error)) AS rmse,
       SUM(ABS(error)) / NULLIF(SUM(ABS(actual_units)), 0) AS wape
FROM errors
GROUP BY model
ORDER BY mae, model;
```

One observation is one product-day for a model. Compare with `gold.forecast_metrics` for the test split and allow for floating-point rounding. Check equal observation counts across candidates. The WAPE result is a ratio. Future dates have no observed target and are excluded.

**10. How would you find a missing or duplicated selected forecast for a product with purchase attempts?**

```sql
WITH requested AS (
    SELECT DISTINCT product_id FROM gold.fact_purchase_demand
), expected AS (
    SELECT s.product_id, r.as_of + g.n AS forecast_date
    FROM requested AS s
    CROSS JOIN gold.run_info AS r
    CROSS JOIN LATERAL generate_series(1, r.horizon) AS g(n)
)
SELECT e.product_id, e.forecast_date, COUNT(f.model) AS selected_rows
FROM expected AS e
LEFT JOIN gold.fact_forecast AS f
  ON f.product_id = e.product_id AND f.forecast_date = e.forecast_date
 AND f.split = 'future' AND f.is_selected
GROUP BY e.product_id, e.forecast_date
HAVING COUNT(f.model) <> 1;
```

Generate each required date first. The left join preserves absent predictions, and counting the matched model column returns zero for those gaps. Filtering on forecast fields in the outer `WHERE` would hide them. Products with no recorded requests are intentionally outside this check.

**11. Which simulated items require a purchase, and what is their position?**

```sql
SELECT r.product_id, r.snapshot_date, i.supplier_id,
       i.on_hand + i.on_order - i.backorders AS position_units,
       r.reorder_point, r.stock_status, r.reorder_quantity, r.is_simulated
FROM gold.fact_replenishment AS r
JOIN gold.fact_inventory_snapshot AS i USING (product_id, snapshot_date)
WHERE r.reorder_quantity > 0
ORDER BY CASE WHEN r.stock_status = 'critical' THEN 0 ELSE 1 END,
         r.reorder_quantity DESC, r.product_id;
```

Joining on both keys matches the decision with the correct snapshot. Compare the result with `/inventory/recommendations`, taking pagination into account. Positive purchase quantities exclude both valid zero orders and unknown recommendations.

**12. Can you independently verify the safety stock and reorder point calculations?**

```sql
WITH expected AS (
    SELECT p.*, r.service_z * p.demand_std * SQRT(p.lead_time_days::float8) AS buffer
    FROM gold.fact_replenishment AS p
    CROSS JOIN gold.run_info AS r
    WHERE p.stock_status <> 'insufficient_data'
)
SELECT product_id, safety_stock, buffer, reorder_point,
       avg_daily_demand * lead_time_days + buffer AS expected_rop
FROM expected
WHERE buffer IS NULL OR safety_stock IS NULL OR reorder_point IS NULL
   OR avg_daily_demand IS NULL
   OR ABS(safety_stock - buffer) > 0.000001
   OR ABS(reorder_point - (avg_daily_demand * lead_time_days + buffer)) > 0.000001;
```

Use the published run's Z value instead of hard-coding the default. The small tolerance allows floating-point differences. This checks formula consistency using stored inputs. Recomputing the inputs themselves from daily demand would be a separate audit.

**13. How do you compare promised and observed lead times for each simulated supplier?**

```sql
SELECT s.supplier_id, s.supplier_name, s.is_simulated,
       COUNT(d.received_date) AS deliveries,
       AVG(d.expected_date - d.ordered_date) AS promised_days,
       AVG(d.received_date - d.ordered_date) AS observed_days,
       100.0 * COUNT(*) FILTER (WHERE d.received_date > d.expected_date)
         / NULLIF(COUNT(d.received_date), 0) AS late_pct
FROM gold.dim_supplier AS s
LEFT JOIN gold.fact_supplier_delivery AS d USING (supplier_id)
GROUP BY s.supplier_id, s.supplier_name, s.is_simulated
ORDER BY late_pct DESC NULLS LAST, s.supplier_id;
```

PostgreSQL subtracts two dates to give elapsed days. A delivery exactly on its promise is on time. The simulated history contains completed receipts. With open orders, define whether to assess overdue but unreceived shipments separately.

**14. How many shoppers placed more than one delivered order?**

```sql
WITH shoppers AS (
    SELECT c.customer_unique_id, COUNT(*) AS purchases
    FROM gold.fact_orders AS o
    JOIN gold.dim_customer AS c USING (customer_id)
    WHERE c.customer_unique_id IS NOT NULL
    GROUP BY c.customer_unique_id
)
SELECT COUNT(*) AS shoppers,
       COUNT(*) FILTER (WHERE purchases > 1) AS repeat_shoppers,
       100.0 * COUNT(*) FILTER (WHERE purchases > 1)
         / NULLIF(COUNT(*), 0) AS repeat_pct
FROM shoppers;
```

Each row inside the CTE represents an observed shopper identifier. An order with many items still contributes one purchase. The result describes repeat purchasing during the observed dataset. A customer who bought just before the cutoff had less time to return.

**15. How can you check that monthly product demand agrees with the daily fact?**

```sql
WITH rebuilt AS (
    SELECT product_id, date_trunc('month', demand_date)::date AS month_start,
           SUM(units) AS units, SUM(revenue) AS revenue
    FROM gold.fact_daily_demand
    GROUP BY 1, 2
)
SELECT product_id, month_start,
       d.units AS rebuilt_units, m.units AS stored_units,
       d.revenue AS rebuilt_revenue, m.revenue AS stored_revenue
FROM rebuilt AS d
FULL JOIN gold.fact_monthly_demand AS m USING (product_id, month_start)
WHERE d.units IS DISTINCT FROM m.units
   OR ROUND(d.revenue::numeric, 2) IS DISTINCT FROM ROUND(m.revenue::numeric, 2)
ORDER BY month_start, product_id;
```

The two inputs must share the same product-month grain. Investigate missing months, duplicated rows, date boundaries and status filters when the query returns differences. Agreement is a useful internal check. Two tables derived from the same incomplete source can still agree, so reconcile the source separately.
