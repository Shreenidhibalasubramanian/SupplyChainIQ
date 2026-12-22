# SupplyChainIQ study guide

A hands-on guide to the Olist warehouse, demand models, simulated replenishment and reporting.

**How to use this book.** Begin with the business decision in Chapter 1. Work with the case study in Chapter 13 while reading the implementation chapters. Practice the 115 questions in Chapter 14, then present the evidence using Chapter 15. Use the [README](../README.md) for installation and the [implementation report](IMPLEMENTATION_REPORT.md) for the exact verification scope.

Data adapted from the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The real historical records end for this analysis on 29 August 2018. Inventory, replenishment and supplier records are simulated.

## Contents

1. [Project introduction](#chapter-1-project-introduction)
2. [Dataset understanding](#chapter-2-dataset-understanding)
3. [Python fundamentals used in the project](#chapter-3-python-fundamentals-used-in-the-project)
4. [Data engineering and ETL](#chapter-4-data-engineering-and-etl)
5. [PostgreSQL and SQL](#chapter-5-postgresql-and-sql)
6. [Business analytics](#chapter-6-business-analytics)
7. [Demand forecasting and machine learning](#chapter-7-demand-forecasting-and-machine-learning)
8. [Inventory intelligence](#chapter-8-inventory-intelligence)
9. [FastAPI and REST APIs](#chapter-9-fastapi-and-rest-apis)
10. [Power BI and the five dashboard pages](#chapter-10-power-bi-and-the-five-dashboard-pages)
11. [Testing and code quality](#chapter-11-testing-and-code-quality)
12. [Docker and the local stack](#chapter-12-docker-and-the-local-stack)
13. [One checkout through the entire system](#chapter-13-one-checkout-through-the-entire-system)
14. [Interview preparation](#chapter-14-interview-preparation)
15. [Project presentation](#chapter-15-project-presentation)
16. [Revision and troubleshooting](#chapter-16-revision-and-troubleshooting)

## Chapter 1. Project introduction

### Begin with a buyer's decision

A buyer opens a report and sees a product selling faster than usual. Should they place another order today? A sales chart alone cannot settle that question. The buyer needs to know what customers requested, how many units actually sold, how long replacement stock takes to arrive, how much is already on order and how much uncertainty to allow for.

**SupplyChainIQ** connects those questions in a runnable e-commerce analytics project. It reads nine marketplace files, validates them, builds PostgreSQL tables, measures historical sales, compares demand forecasts and applies an inventory policy. The API and dashboards let someone inspect the reasoning behind an individual recommendation.

Three ideas recur throughout the project.

1. **A transaction records an event.** An item row tells us that someone placed a request for a product. Related records tell us about payment and delivery.
2. **A forecast estimates an unknown quantity.** It is a prediction with measurable error. We can hide recent dates from a model and then compare its predictions with the recorded requests.
3. **A recommendation applies a policy.** It combines an estimate with assumptions about stock and delivery. A different lead time, service target or purchase already in transit can change the decision even when the sales history stays identical.

The distinction matters because Olist records marketplace transactions. It supplies no warehouse ledger. A recommendation produced here is a **simulated planning exercise**. Never describe a generated shortage as an observed Olist stockout or a generated purchase as money the company actually spent.

### Why different teams care

| Person | Question they bring | Where to investigate |
|---|---|---|
| Business analyst | Which categories generated revenue, and when did sales change? | `gold.v_category_performance`, `gold.v_monthly_sales`, Executive Overview |
| Operations analyst | Which customer regions experienced slower deliveries? | `gold.fact_orders` joined to `gold.dim_customer`, Chapter 14 SQL exercise 3 |
| Demand planner | Is a sophisticated model better than repeating a recent pattern? | `src/forecasting.py`, `gold.forecast_metrics`, Demand Forecast |
| Inventory buyer | For which products does the scenario suggest an order? | `src/inventory.py`, `/inventory/recommendations`, Inventory Intelligence |
| Data engineer | Can a second run reproduce the totals and detect a damaged input? | `src/ingestion.py`, `src/warehouse.py`, `data/processed/report.json`, `tests/` |

The commercial tension is straightforward. Ordering too little can leave a buyer waiting. Ordering too much occupies space and ties up cash. The project demonstrates a way to balance those risks. Pricing by itself cannot tell us the cost of holding an item or the profit lost from a shortage, so the project does not claim a financial saving.

### Read the result before studying the machinery

For the inspected Olist extract, purchases ultimately marked delivered generated **BRL 13,221,498.11** in item prices across **96,478 checkouts** and **110,197 units**. Dividing the first figure by checkouts gives **BRL 137.04** per order. Freight is separate. This is merchandise sales value, with no deduction for seller fees or cost of goods.

The default forecast run selected the 28-day moving average on validation error. On the final test window, the weekly seasonal baseline achieved a smaller mean absolute error. That difference is useful evidence. You can explain how the comparison was kept fair and why a more complicated algorithm did not automatically become the preferred solution. Chapter 7 examines the size and limits of these scores.

### Follow the entry point

Open `src/pipeline.py`. The two most useful functions to find first are `main()` and `run()`. The former reads command-line settings. The latter controls the sequence of work.

| Inside `run()` | Purpose | Evidence you can inspect |
|---|---|---|
| `paths_for()` and `stage()` | Locate, parse and validate all inputs | Header checks, missing values and duplicate counts |
| `warehouse.build_sales()` | Load Bronze and Silver, then build reporting tables using SQL | Order totals, item details, dated demand and product dimensions |
| `forecast()` | Compare historical predictions and estimate future requests | Candidate errors and product-day predictions |
| `plan_inventory()` | Simulate balances and suppliers, then apply the policy | One balance and one planning record per product |
| `warehouse.audit()` | Check totals, coverage and arithmetic before publishing | Named checks in the run report |

The batch process builds the data. A separate FastAPI process reads the published tables. Opening the dashboard does not retrain the forest. Once you understand this distinction, it becomes much easier to diagnose whether a problem belongs to ingestion, calculation or presentation.

### First exercise

After installing the Python dependencies as described in the README, try this from the repository root. This command checks synthetic inputs without requiring a running database.

```bash
python -m src.pipeline --demo --inspect
```

Look for `source`, `as_of`, `files.orders.delivered_orders` and `files.order_items.raw` in the printed JSON. In the demo, one order is canceled and several checkouts have multiple item lines. Explain why the two counts differ. The command writes the marked demo inputs to their own directory. Inspection stops before publishing tables, model scores or permanent Gold exports.

**Interview checkpoint.** Describe the platform in one sentence, then name one fact, one prediction and one assumption. A good answer uses an item price as the fact, requested units over the next 14 days as the prediction and supplier lead time as the assumption.

## Chapter 2. Dataset understanding

### What is in the source?

The [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) is a collection of related marketplace extracts. CSV means comma-separated values. A header names the fields and each record supplies a value for each field. Quotes allow text to contain commas and even newlines. Use a CSV reader when counting records, especially with review comments.

The project's input contract lives in `src/contract.py`. It lists every expected header in order. For the inspected Olist files, the table below shows **raw records** before duplicate removal. The source names and spelling, including the two product fields ending in `lenght`, are deliberate. See [the data dictionary](DATA_DICTIONARY.md) for all 52 field positions and types.

| File | Raw records | What one row represents | Fields to recognize |
|---|---:|---|---|
| `olist_orders_dataset.csv` | 99,441 | One checkout | `order_id`, `customer_id`, status, purchase and delivery timestamps |
| `olist_order_items_dataset.csv` | 112,650 | One requested unit | Order and line IDs, product, seller, price, freight |
| `olist_products_dataset.csv` | 32,951 | One catalog product | Product ID, category, photo count, weight and dimensions |
| `olist_sellers_dataset.csv` | 3,095 | One marketplace merchant | Seller ID, city, state, postal prefix |
| `olist_customers_dataset.csv` | 99,441 | An order-linked customer record | `customer_id`, `customer_unique_id`, customer location |
| `olist_order_payments_dataset.csv` | 103,886 | A payment component | Order ID, sequence, method, installments and amount |
| `olist_order_reviews_dataset.csv` | 99,224 | A review observation | Review and order IDs, score, optional comment and timestamps |
| `olist_geolocation_dataset.csv` | 1,000,163 | A postal location observation | ZIP prefix, latitude, longitude, city and state |
| `product_category_name_translation.csv` | 71 | A category lookup | Original Portuguese key and English label |

Counting all nine files gives **1,550,922 records**. This number includes coordinates, payments, comments and other records that are not sales. The cleaned layer contains **1,289,091 records** after removal of 261,831 exact repeats in geolocation. Even after cleaning, many geographic points can describe the same prefix.

### Understand keys by following one purchase

A key is a value, or a combination of values, that identifies a record. The **grain** tells us exactly what a record represents. For example, `order_id` identifies an order. To pick a particular line inside the order we also need `order_item_id`.

The following example comes from the inspected Olist files. You can look it up after loading the original dataset. A synthetic demo has its own IDs.

```sql
SELECT o.order_id, o.purchase_date, o.delivered_date, o.estimated_date,
       i.order_item_id, i.product_id, i.price, i.freight_value
FROM gold.fact_orders AS o
JOIN gold.fact_order_items AS i USING (order_id)
WHERE o.order_id = '32e4fa9bb468884309b58b9348de70c3'
ORDER BY i.order_item_id;
```

The `FROM` line begins with delivered checkouts. The `JOIN` adds matching item lines. The `WHERE` line isolates the checkout. The last line fixes the display sequence. Both lines refer to the same product. The two line numbers explain why keeping only one record per product per order would lose a genuine sale.

| Detail | Observed value |
|---|---|
| Purchase | 4 July 2018 |
| Customer received it | 7 July 2018, before the 23 July promise |
| Line 1 | BRL 59.00 merchandise and BRL 13.07 freight |
| Line 2 | BRL 59.00 merchandise and BRL 13.07 freight |
| Total merchandise | BRL 118.00 across two units and one checkout |
| Total including freight | BRL 144.14 |

Now check the payment file through Silver.

```sql
SELECT payment_sequential, payment_type, payment_value
FROM silver.order_payments
WHERE order_id = '32e4fa9bb468884309b58b9348de70c3'
ORDER BY payment_sequential;
```

A card covered BRL 124.14 and a voucher covered BRL 20.00. The two payment records together match this checkout's total including freight. If you joined both payment rows to both item rows using `order_id`, each line would appear twice. You would report BRL 236.00 in merchandise instead of BRL 118.00. This error can leave the SQL syntactically valid and the dashboard visually convincing.

**Rule to remember.** Choose the required grain before joining tables. When you need one row per order, summarize each one-to-many detail table to one row per order first. The view `gold.v_order_context` in `sql/05_views.sql` applies that pattern to payments and reviews.

### Other relationships worth explaining

- **Customers.** The checkout links to `customers` through `customer_id`. Use `customer_unique_id` to investigate repeat shopping across checkouts. Two equal row counts for customers and orders do not establish that every shopper bought only once.
- **Products and sellers.** Each line identifies the SKU and the merchant that sold it. A SKU is the product identifier used for planning here. The seller does not establish who supplies replacement warehouse inventory.
- **Categories.** Look up the Portuguese product category in the translation file. Keep the original label if a translation is absent. The 610 products with blank category values still belong in the catalog and receive the `unknown` label.
- **Geography.** A ZIP prefix can point to many coordinates. The state report uses customer state directly, so multiple coordinate observations cannot multiply the order total.
- **Delivery.** Eight of the 96,478 orders marked delivered have no customer delivery timestamp. They still contribute sales. Only 96,470 can be assessed for elapsed time and lateness. Unknown delivery time is different from same-day delivery.

### Two time series answer two questions

The source contains purchases from September 2016 to October 2018. The last purchase that eventually received a delivered status was **29 August 2018**. The project uses this date as the common observation cutoff, stored in `gold.run_info.as_of`. It differs from `loaded_at`, the timestamp when the pipeline actually ran.

| Series | Included item lines | How to interpret it |
|---|---:|---|
| `gold.fact_purchase_demand` | 112,649 | Recorded requests through the cutoff, including purchases that later failed or were canceled. Used to evaluate and forecast gross demand. |
| `gold.fact_daily_demand` | 110,197 | Units on delivered orders grouped by purchase date. Used for merchandise sales and the inventory engine's historical mean and variability. |

One of the 112,650 raw item lines is dated after the cutoff. The difference between the two series through that date is 2,452 units. You can verify both totals with a sum of the `units` column. A count of rows would give product-days because the tables are already grouped.

Why separate the series? At checkout time a system sees a request. It can take days to learn whether the order is delivered. Forecasting only the requests that will eventually succeed would use a later outcome to shape earlier history. Conversely, counting canceled checkouts as fulfilled revenue would inflate sales. The split preserves two useful definitions, with a tradeoff. Gross demand can exceed future fulfilled sales and lead to overly cautious stock targets.

There are other limits. The data cannot tell us how many shoppers abandoned a purchase because a product was missing. A gap in recorded requests can mean low interest, no availability or a missing feed. The cutoff is a retrospective choice based on the extract. For real-time claims we would need to know when each event actually arrived in the system.

### Check the boundaries yourself

With the original Olist files extracted under `data/raw/`, run `python -m src.pipeline --inspect` with `DATA_MODE=olist`. Compare the raw and Silver geolocation counts. Next, inspect the delivery timestamp null count for all orders and the separate delivered-order count with missing receipts. Why are those two numbers different?

**Answer.** Across all order statuses, 2,965 customer delivery timestamps are missing. Many checkouts never reached the delivered state. Among the delivered subset, only eight receipt times are missing. Each question needs its own denominator.

**Interview checkpoint.** Explain why the same checkout can produce two units, two payments, one order and one delivery measurement. Then say which series includes a later-canceled request and why.

## Chapter 3. Python fundamentals used in the project

### How to practice

Open a terminal in the repository root, activate the Python environment from the README and enter `python`. Paste the runnable examples one at a time. A blank line ends an indented block in the interactive prompt. The sections marked **source excerpt** isolate lines from a larger function. Read them alongside the named file because their surrounding variables are defined there.

### Names, values and types

A variable gives a name to a value. In `src/pipeline.py`, `run()` accepts settings including `demo`, `horizon` and `service_z`. The interpreter needs to know what operation makes sense for each value. Adding two numbers calculates a sum. Adding two strings joins their characters.

| Example | Python type | Purpose here |
|---|---|---|
| `"olist"` | `str` | Selects a source label. Postal prefixes and product identifiers are also strings. |
| `14` | `int` | Forecast horizon in whole days |
| `1.65` | `float` | Service factor used in the safety stock calculation |
| `False` | `bool` | A flag controlling whether to generate demonstration data |
| `None` | `NoneType` | An unavailable output, such as a withheld reorder quantity |
| `date(2018, 8, 29)` | `datetime.date` | A calendar cutoff, suitable for date arithmetic |
| `Path("data/raw")` | `pathlib.Path` | A location that can be joined to a filename |

Try this example.

```python
from datetime import date, timedelta
from pathlib import Path

end = date.fromisoformat("2018-08-29")
horizon = 14
print(end + timedelta(days=horizon))
print(Path("data/raw") / "olist_orders_dataset.csv")
print("2" + "3", int("2") + int("3"))
```

The first answer is 12 September 2018. Days one through fourteen start the day after the cutoff. The slash between a `Path` and a filename joins them using the operating system's conventions. The last line prints `23 5`. It explains why leaving an amount as text can produce an incorrect calculation or an error. For postal prefixes, converting to numbers can lose meaningful zeros.

**Mistake to avoid.** `None` and zero carry different information. An inventory value of zero means a known quantity. An unavailable recommendation needs a review. Replacing every missing number with zero destroys that distinction.

### Lists, dictionaries, tuples and sets

A **list** is an ordered collection that can change. A **dictionary** lets you look up a value by a named key. A **tuple** is an ordered group whose members cannot be reassigned. A **set** keeps unique elements and supports membership checks. Run this against the real project constants.

```python
from src.contract import HEADERS
from src.ingestion import KEYS, MONEY, ORDER

print(ORDER[0])
print(HEADERS["order_items"].split())
print(KEYS["order_items"])
line_key = ("32e4fa9bb468884309b58b9348de70c3", 2)
print(line_key[1], "price" in MONEY)
```

Python starts counting positions at zero. `ORDER[0]` selects `customers`, one of the parent tables loaded before orders. `HEADERS` is a dictionary. Looking up `"order_items"` returns a string, and `.split()` turns it into a list of expected column names. `KEYS` tells the duplicate checker to use both order ID and line number. The example tuple identifies the second item from Chapter 2. `"price" in MONEY` is true, so the cleaning function applies currency validation.

**Why use several collections?** The order of CSV fields matters because the bulk loader maps fields by position. A set of headers would hide a swapped-column error. Conversely, a field either belongs to the money rules or it does not. A set is suitable for that decision.

### Functions, parameters and conditions

A function names a repeatable piece of work. Here is the full `filename()` function from `src/contract.py`.

```python
def filename(name: str) -> str:
    if name == "translation":
        return "product_category_name_translation.csv"
    return f"olist_{name}_dataset.csv"
```

Read it from the first line down.

1. `def` defines the function. The parameter `name` receives the argument supplied by the caller. The annotations say the expected input and result are strings.
2. `if` tests a condition. `==` compares two values. A single `=` assigns a value to a name.
3. The indented `return` handles the unusual translation filename and ends the call immediately.
4. For every other input, the formatted string places the short table name between the fixed prefix and suffix.

Try `filename("orders")` and `filename("translation")`. The first gives `olist_orders_dataset.csv`. The second returns exactly the exceptional filename in the file list. Python type hints help readers and development tools. Python itself does not automatically reject every call that violates a hint. That is why the project still checks inputs explicitly.

### Modules, packages and imports

A Python file such as `src/forecasting.py` is a **module**. The project groups modules into packages such as `src` and `api`. An import allows one module to use another's functions. For example, `from src.forecasting import forecast` gives the pipeline access to `forecast()`.

The command `python -m src.pipeline` tells Python to run the module in its package context. At the bottom of `src/pipeline.py`, the `if __name__ == "__main__"` guard calls `main()` when run directly as a module. Importing `run` in a test therefore does not automatically launch the full job. Launch from the repository root so Python can find the packages.

### Loops and failure handling

A loop repeats a block. This **source excerpt** from `stage()` in `src/ingestion.py` shows how the job handles each source file.

```python
for name in ORDER:
    path = paths[name]
    raw = read_raw(name, path)
    df = clean(name, raw)
```

Each pass picks the next table name, looks up its file path, reads its original values, then produces a separate cleaned table. The rest of the loop checks relationships and records the quality profile. Processing files in order allows the code to remember valid product IDs before validating order items.

An **exception** signals that the function cannot continue normally. A missing file raises `FileNotFoundError`. A conflicting key raises `ValueError`. The command-line entry point catches expected failures, records a message and returns a nonzero exit status. That status matters to Compose because the API depends on successful completion of the initial data load.

Try the following example. It uses a temporary empty folder, so you need not move any source files.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from src.ingestion import paths_for

with TemporaryDirectory() as folder:
    try:
        paths_for(Path(folder), "olist")
    except FileNotFoundError as error:
        print("olist_orders_dataset.csv" in str(error))
```

The answer is `True`. The `with` block clears its temporary folder on exit. The `except` block handles the specific failure being demonstrated. Catching every possible exception and continuing with an empty table would disguise a broken input as a day with no business.

### Pandas in a small, testable example

A **DataFrame** is a table with named columns. A **Series** is a single sequence, such as the column returned by `frame["price"]`. In `read_raw()`, Pandas reads source values as strings, recognizes empty fields and handles the optional UTF-8 byte-order marker. In `clean()`, each column is converted according to its business meaning.

Run this example with two synthetic item rows. The third input intentionally repeats the first.

```python
import pandas as pd
from src.contract import HEADERS
from src.ingestion import clean

line = ["DEMO-A", "1", "SKU-A", "SELLER-A", "2018-07-06 17:31:30", "59.00", "13.07"]
second = line.copy()
second[1] = "2"
raw = pd.DataFrame([line, second, line], columns=HEADERS["order_items"].split(), dtype="string")
items = clean("order_items", raw)
print(len(raw), len(items))
print(items.groupby("order_id")["price"].sum().to_dict())
print(items["shipping_limit_date"].dt.date.iloc[0])
```

The answers are three raw rows, two cleaned rows, a total of 118.0 for `DEMO-A` and a shipping deadline date of 6 July 2018. The second row stays because its line number differs. `groupby` puts matching order IDs together. Selecting `price` chooses the measure, `sum()` combines the two amounts and `to_dict()` makes the small result easy to read. The `.dt` accessor works because cleaning converted the timestamp.

Now look at three **source excerpts** inside `clean()` and `stage()`.

| Expression | What it does | Why it matters |
|---|---|---|
| `frame = raw.drop_duplicates().copy()` | Removes identical rows and creates an independent working table | The original remains available for the quality report. |
| `frame.duplicated(KEYS[name]).any()` | Checks whether any designated key is repeated after exact deduplication | Two disagreeing prices for one line are a conflict. The code refuses to choose a price arbitrarily. |
| `bad = ~df[key].isin(parent_ids[key])` | Checks membership for each row and reverses the Boolean result with `~` | True marks a reference with no matching parent. Summing these flags counts orphans. |

**Exercise.** Change the last row's price in memory by running `raw.loc[2, "price"] = "75.00"`. Then run `clean("order_items", raw)` again. You should see a conflicting duplicate key error. Explain why keeping the last row would be unsafe. Reset by rerunning the whole small example.

### NumPy and model error

NumPy performs calculations across arrays. In `src/forecasting.py`, `score()` takes an array of observed values and another with predictions in the same order. It checks matching shapes and computes an error for each pair.

```python
import numpy as np
from src.forecasting import score

actual = np.array([2, 6])
predicted = np.array([1.0, 9.0])
print(score(actual, predicted))
```

The model missed the first observation by −1 and the second by +3. The project uses `error = predicted.astype(float) - actual` to calculate both errors in one operation. The conversion allows fractional forecasts. `np.abs(error).mean()` gives 2. Squaring the errors, averaging and taking the square root gives approximately 2.236. The sum of absolute errors divided by the sum of absolute actuals equals 0.5. Chapter 7 gives the business meaning of each metric.

**Exercise.** Replace the actuals with `np.array([0, 0])` while keeping the predictions. MAE remains measurable at five units. The relative score WAPE becomes `None` because division by zero would be undefined. Equal array shapes do not prove that the correct items were paired. Product and date order must also match.

### Put the pieces together

This **source excerpt** from `src/pipeline.py` connects the data work to the decision.

```python
ids = read("dim_product").product_id.tolist()
models = forecast(read("fact_purchase_demand"), ids, end, horizon)
planning = plan_inventory(read("fact_daily_demand"), ids, end, models["fact_forecast"], service_z)
```

The first line reads the exported catalog and creates a list of its identifiers. The second passes gross requested units, the complete catalog, the cutoff and the horizon to the forecasting module. Its return value is a dictionary of DataFrames. The last line chooses the forecast table by key and combines it with delivered-demand history and the service factor. The resulting dictionary holds simulated supplier, receipt, stock and recommendation tables.

**Interview checkpoint.** Read those three lines aloud without saying the Python punctuation. Explain the business meaning of each input, why the two demand tables differ and how you would test the planning function without training a model. A useful answer starts with a tiny known set of forecasts and a manually calculated expected order quantity.

## Chapter 4. Data engineering and ETL

### Follow two files from the same checkout

**Extract, transform and load** means finding the right records, making their meaning consistent, and placing them where the next person or program can use them. A data engineer also needs to answer which files arrived, whether their structure changed and whether a broken batch replaced yesterday's numbers. Our program performs part of the transformation in Pandas and finishes the aggregations in PostgreSQL. That last step is often called ELT, because SQL transforms data after it has been loaded.

Run these from the project root in the active Python environment. `--inspect` is a useful first step when you do not have a database ready.

```bash
python -m src.pipeline --inspect
python -m src.pipeline --demo --inspect --data-dir .tmp/practice
```

The first command expects real CSVs in `data/raw`. The second explicitly creates synthetic files in an isolated practice folder. Both print a JSON profile and stop before connecting to a warehouse. A temporary copy of the cleaned data is discarded in this mode. The full command without `--inspect` publishes that profile with results at `data/processed/report.json`.

### Extract with a contract

1. `src/config.py` establishes the project root from its own file path. `load_dotenv` reads settings from a private file. `main()` in `src/pipeline.py` resolves flags and passes values to `run()`. The default horizon is 14 days. The program accepts 1 through 90 and checks that Z is finite and non-negative.
2. `paths_for()` in `src/ingestion.py` constructs nine paths from `src/contract.py`. If a file is missing it reports its name and the download link. Demo generation uses a marker to keep synthetic fixtures separate. If the marker and mode disagree the run stops. A marker helps prevent mistakes but cannot authenticate arbitrary replacement data. Compare the recorded source digests before treating a new extract as identical.
3. `read_raw()` reads identifiers as text with UTF-8 BOM handling. It checks ordered headers because PostgreSQL bulk loading is positional. Swapping the two names in the translation file could otherwise silently turn English labels into category keys.
4. `stage()` processes the inputs one table at a time. It keeps parent keys in memory to validate children. It records file name, SHA-256 digest, counts, nulls and inferred working types. The fingerprint identifies a particular version of an input. An identical file renamed or copied elsewhere retains the same digest.

### Transformation rules in context

Look for these statements in `clean()` and `stage()`.

```python
frame = raw.drop_duplicates().copy()
# Later, after the columns have been converted
if name in KEYS and frame.duplicated(KEYS[name]).any():
    raise ValueError(f"{name}: conflicting duplicate key {KEYS[name]}")
```

The first line removes rows whose complete input values repeat. The next check asks a different question. Has the same business identity appeared with two competing sets of facts? For example, two prices for the same order and line would pass an all-column uniqueness check. Resolving that conflict requires a source correction. Silently keeping the latest file row would make the result depend on the input ordering.

```python
bad = ~df[key].isin(parent_ids[key])
if bad.any():
    raise ValueError(f"{name}: {bad.sum()} orphan {key} references")
```

`isin` checks each child identifier against the known parent index. The tilde reverses True and False. The next line raises if even one child would lose its parent. In a larger system the team might quarantine such records and agree on a rejection threshold. Here structural problems abort the batch. The database enforces relationships again when typed rows are inserted.

| Observed condition | Action and explanation |
| --- | --- |
| 261,831 repeated location rows | Preserve all in Bronze and deduplicate exact rows in Silver. Several valid observations can share one prefix. |
| 33 unique location rows outside a coarse Brazil bounding box | Count for review, retain because the rectangle is a screening heuristic. Customer state powers regional reporting. |
| 610 products lacking a category and 13 products with an untranslated category | Use `unknown` for absent names. Keep the Portuguese label where an English equivalent is missing. |
| 775 order headers without line items | Retain them in Silver. None is marked delivered. An unmatched delivered order would fail the run. |
| 8 delivered orders lacking delivery time | Keep sales and leave duration and lateness unknown. A zero would imply same-instant delivery. |
| 23 handoffs recorded after final delivery | Record a warning count and avoid using the carrier leg to compute transit times. The headline KPI uses purchase and customer receipt times. |
| Negative prices, conflicting line keys, invalid scores or broken parent links | Reject on validation. Do not repair by guessing. |

Try changing a price to `-1` inside the test fixture in `tests/test_ingestion.py`. The program fails before touching the warehouse. Changing a comment to an empty field has a different result because comments are optional. A good interview answer explains *why* each difference matters.

### Three layers and one publication

**Bronze** has the original rows in text columns. `sql/01_bronze.sql` defines the nine tables and a manifest. Raw CSVs remain the byte-level record. A text table does not retain CSV quoting or line endings.

**Silver** has typed values, valid keys and consistent postal codes. `sql/02_silver.sql` defines the constraints. The temporary directory contains one cleaned CSV for each input. A complete run moves the cleaned CSVs into `data/processed/silver`. Pandas stages the files before the database transaction to keep validation failures cheap. Inside the transaction the program loads the original and the corresponding cleaned file for each table.

**Gold** contains decision-ready entities, events and summaries. `warehouse.build_sales()` writes `gold.run_info`, runs `sql/04_transform.sql` and `sql/05_views.sql`, then exports the sales facts. Only those outputs feed the Python models. The resulting forecast and planning tables are copied back to PostgreSQL and represented in the Gold folder. Simulated tables also appear under `data/simulated/supply`.

### Idempotency, logging and recovery

**Idempotent** means that repeating a run with the same files and settings produces the same business state. It does not imply identical timestamps, unsorted CSV row order or physical database pages. `warehouse.initialize()` acquires a transaction-level lock. On first run it creates schemas. On refresh it checks a version marker and resets a fixed list of related tables in one transaction. This avoids stacking a second copy of every order. It refuses to refresh unrelated schema names or replace an Olist warehouse with demo data.

`src/db.py` wraps the connection in a context manager. Success commits the SQL work. An exception rolls it back. `warehouse.audit()` checks delivered totals, daily and monthly rollups, gross purchases, future coverage, planning formulas and one plan per SKU. Only after these pass does the program finish its database transaction. `publish()` then moves the staged folders into place. A filesystem and PostgreSQL are separate systems. If disk publication fails after commit, the database might be newer than the CSVs. Compare `loaded_at`, fix the storage issue and rerun. Use a single publisher per output directory.

Read the last successful log line first. A file name followed by counts means parsing succeeded. A `COPY` message identifies the table pair being loaded. A forecast winner means the evaluation reached model selection. `main()` reports failures with a nonzero exit so a dependent service can stop.

**Interview exercise.** Describe a failed load after 90% of the files are copied. Which tables can a new user see? The transaction rolls back. The previous committed warehouse survives. Readers may wait while a refresh holds locks. A high-traffic deployment should use a separate staging schema and a short publication window.

## Chapter 5. PostgreSQL and SQL

### Think in rows before writing a join

PostgreSQL is a relational database. A table describes a set of rows with named, typed columns. A **primary key** identifies one row and a **foreign key** requires a corresponding row elsewhere. **Grain** means what exactly one row records. Say the grain aloud before deciding whether a sum or count is valid.

| Object | Grain | Key or important relationship |
| --- | --- | --- |
| `dim_product` | One catalogue SKU | `product_id` links to items, both demand series, forecasts and inventory. `category_id` links to `dim_category`. |
| `dim_customer` | One order-linked customer identifier | `customer_id` joins orders and items. Use `customer_unique_id` to identify repeat shoppers. |
| `dim_seller` and `dim_supplier` | One observed marketplace seller or one simulated vendor | Separate identifiers prevent a false supplier relationship. |
| `dim_date` | One calendar date | Includes dates without orders and the future horizon. Monthly records use the first of the month. |
| `fact_orders` | One delivered checkout | `order_id`. Use this grain for shipment rates or counts across baskets. |
| `fact_order_items` | One delivered line | `order_id, order_item_id`. A three-item basket has three rows. |
| `fact_daily_demand`, `fact_purchase_demand` | One SKU on a date with activity, for delivered or gross units respectively | `product_id, demand_date`. Missing calendar days need explicit handling. |
| `fact_monthly_demand` | One SKU in one active sales month | `product_id, month_start`. Summing this and the daily table together double counts. |
| `fact_forecast` | One model estimate per SKU, date and split | A partial unique index allows only one selected row per product and date. |
| `fact_inventory_snapshot` and `fact_replenishment` | One balance and one decision per SKU and snapshot date | Join on both fields. The decision references the balance. |
| `fact_supplier_delivery` | One simulated receipt | `delivery_id`. Its supplier key connects to the promised lead time. |

This is a set of related stars sharing dimensions. Facts hold events or measurements. Dimensions hold the names and attributes used to group them. The category relationship is a small snowflake extension. The product table also carries its display name to simplify serving catalog pages. See the [data dictionary](DATA_DICTIONARY.md) for all columns.

### Build a basket with a common table expression

Read this section of `sql/04_transform.sql`. A **common table expression** (CTE) names a temporary query result for the current statement. You can run this excerpt as a standalone query.

```sql
WITH basket AS (
 SELECT order_id, sum(price) AS revenue, count(*) AS units
 FROM silver.order_items GROUP BY order_id
)
SELECT order_id, customer_id, order_purchase_timestamp::date, revenue, units
FROM silver.orders JOIN basket USING(order_id)
WHERE order_status='delivered'
ORDER BY revenue DESC, order_id
LIMIT 5;
```

- `FROM` starts with all order lines. `GROUP BY` collects lines with the same checkout key. `sum(price)` adds their merchandise amounts. `count(*)` works because one line represents one unit in Olist.
- The inner `JOIN` keeps matches. `USING(order_id)` compares the two identically named keys. Both sides are now at most one row per order. A `LEFT JOIN` would retain unmatched rows from the left as well, useful when showing products with no recorded sale.
- `::date` discards time for calendar reporting. The filter chooses delivered orders. Sorting by amount and then by ID breaks ties consistently before limiting the display.
- The full insert also computes elapsed seconds divided by 86,400. The comparison for lateness uses dates, so an order arriving at 18:00 on its promised date counts as on time.

**A common error.** Two lines and two payments for one order produce four rows if joined directly. Both item amounts and payments would be repeated. `gold.v_order_context` reduces payments and ratings to order grain before joining. The same issue arises with many location observations per ZIP prefix. Aggregate those first if you need coordinates.

### Read a window without losing the underlying rows

```sql
SELECT month_start, revenue,
       lag(revenue) OVER (ORDER BY month_start) AS prior_revenue
FROM gold.v_monthly_sales
ORDER BY month_start;
```

A group collapses rows. A **window function** keeps each input row and looks at neighbors. `lag` returns the preceding row in month order. If November is absent, October is the preceding row for December. The full `gold.v_growth` checks adjacency before computing a month-over-month change. An unknown prior month or zero denominator yields null. Another example in `sql/06_analysis.sql` uses `dense_rank()` within each category. Two products tied for first share rank 1 and the next rank is 2. A top-three rank query may therefore return more than three products.

### What changes speed or reliability?

A primary key creates an index. A composite index beginning with `product_id` supports per-product history lookups. `orders_day` helps restrict purchase dates. `stock_priorities` supports status and quantity queries. Extra indexes take storage and make each load more expensive. A planner can reasonably scan an entire table for a company-wide total.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT forecast_date, predicted_units
FROM gold.fact_forecast
WHERE product_id = '2b4609f8948be18874494203496bc318'
  AND split='future'
ORDER BY forecast_date;
```

Read estimated versus actual rows, the scan method and whether extra sorting was needed. `ANALYZE` in an execution plan runs the statement, so practice with SELECT. Avoid claiming an index helped until comparing measured plans on representative data. Embedded timings are unsuitable as estimates of server performance.

**Practice.** Run `sql/06_analysis.sql`, then solve Chapter 14's SQL questions 1, 2 and 15. If you can reconcile order totals to item and month totals, you have verified the grains instead of memorizing a query.

## Chapter 6. Business analytics

### Translate the business question into a denominator

These results come from the verified Olist run. Sales are attributed to purchase dates for orders with final status delivered. Currency is BRL. Historical totals are retrospective. A buyer looking at an order on its purchase day would not yet know the final status.

| KPI | Calculation and code | Interpretation and check |
| --- | --- | --- |
| Merchandise revenue | `sum(price)` on delivered items, reconciled in `v_overview` | R$13,221,498.11. Freight, fees and product costs have different meanings. There is no profit calculation here. |
| Orders | Count of `fact_orders` rows or distinct delivered item order IDs | 96,478 checkouts. Counting item rows instead would overstate traffic. |
| Units | Sum of basket units or count of delivered lines | 110,197. Total divided by orders gives about 1.14 units per checkout. |
| Average order value | Total item revenue ÷ delivered orders | R$137.04. A simple average of line prices weights baskets incorrectly. |
| Monthly revenue | Sum basket revenue grouped by purchase month, `v_monthly_sales` | November 2017 led with R$987,765.37. A peak alone does not establish a promotion's effect. |
| Month-over-month growth | Change from prior adjacent month ÷ prior value in `v_growth` | May to June 2018 fell from R$977,544.69 to R$856,077.86, about 12.43%. Compare complete months. |
| Product demand | Count lines by SKU and purchase date, then sum by month | 92,587 delivered SKU-days and 60,881 SKU-months with activity. `fact_purchase_demand` instead counts recorded requests across statuses. |
| Best and slow sellers | Sort `v_product_performance` by units, then revenue and product ID | Top product `aca2eb7d00ea1a7b8ebd4e68314663af` sold 520 units. 735 products have no delivered lines. Check age and visibility before calling a product unpopular. |
| Category mix | Group item prices, lines and distinct orders by `category_name` | Health and beauty led sales value at R$1,233,131.72. Bed, bath and table sold 10,953 units. Counts of orders across categories can overlap. |
| Seller performance | Group delivered units, item revenue and distinct orders by seller, `v_seller_performance` | The leader earned R$226,987.93 in merchandise sales. A multi-seller basket contributes once to each relevant seller. |
| Regional sales | Group each basket by the customer state in `v_region` | SP accounted for R$5,067,633.16, approximately 38.33%. This is customer geography, not the seller's dispatch location. |
| Average delivery duration | Mean elapsed seconds from purchase to customer receipt ÷ 86,400 | 12.56 days from 96,470 known durations. Do not multiply a shipment's weight by its number of products. |
| Late percentage | 100 × known receipts strictly after estimated date ÷ assessed orders | 6,534 ÷ 96,470 = 6.77%. `avg(is_late::int)` ignores unknowns and maps true to 1. |
| Repeat shoppers | Count unique shopper IDs with multiple delivered orders ÷ unique delivered shoppers | 2,801 of 93,358, about 3%. Customers near the end have a shorter opportunity to return. |
| Supplier reliability | Average receipt date minus order date and proportion later than promised in `v_supplier_performance` | The 72 events are simulated. Compare to the planned lead time for each vendor and check sample size. |

### Two practical investigations

**First, which category should we prioritize?** A value question and a volume question need different sorts. Execute both and compare the rows.

```sql
SELECT * FROM gold.v_category_performance ORDER BY revenue DESC LIMIT 5;
SELECT * FROM gold.v_category_performance ORDER BY units DESC LIMIT 5;
```

A category with higher ticket prices can win on revenue without creating the most packing work. For a staffing discussion use orders and units. For a margin discussion ask for costs. Do not use the highest revenue as evidence of highest profit.

**Second, did demand collapse in August?** Recorded gross units fell from 283 on 20 August to 16 on 29 August. The extract ends sparsely. A partial data feed can look like a business decline. Compare prior cutoffs, ask whether ingestion is complete and avoid projecting that tail as a permanent change.

```sql
SELECT demand_date, sum(units) AS requested
FROM gold.fact_purchase_demand
WHERE demand_date >= DATE '2018-08-20'
GROUP BY demand_date ORDER BY demand_date;
```

**Interview checkpoint.** Ask which date, which order statuses, which prices, what unit and which denominator each metric uses. If a manager asks why the payment total differs from merchandise revenue, first isolate freight and payment coverage at order grain. Do not join all transactions to lines to force agreement.

## Chapter 7. Demand forecasting and machine learning

### Start with the decision

Imagine placing orders for the next two weeks. Which products will customers try to buy, and in what quantities? A **time series** records a measurement at ordered intervals. Here an observation is one product's count on one calendar day, and the **horizon** is the number of future days to predict. The default horizon is 14. Forecasts can be fractional. A prediction of 0.25 units per day means an expected total of 3.5 units over 14 days.

Read `sql/04_transform.sql` before opening `src/forecasting.py`. The two daily tables answer different questions.

| Table | What a unit means | Where it goes |
| --- | --- | --- |
| `gold.fact_purchase_demand` | One recorded order line by purchase date, across all final statuses up to the cutoff | Forecast target and lag features |
| `gold.fact_daily_demand` | One line on an order eventually marked delivered, grouped by the original purchase date | Retrospective sales, average daily demand and inventory volatility |

A cancellation can occur after purchase. Filtering the training inputs by eventual delivery would give the model information a planner did not have when the customer placed the order. The gross signal includes later cancellations and can overstate eventual fulfillment. It also misses customers who walked away without placing an order. Neither series measures unmet demand. The simulated inventory fields have no role in training.

In the verified Olist run, 112,649 purchase attempts occupied 94,590 nonempty product-days through 29 August 2018. The delivered-sales series has 110,197 units on 92,587 product-days. The cutoff is the latest purchase date among delivered orders in this historical extract. It is an analysis boundary, with no assurance that every recent order was captured.

### Trace the Python functions

1. `src/pipeline.py` calls `forecast()` with the purchase-demand export, the catalogue IDs, the cutoff and the horizon. `demand_history()` checks dates, product membership, whole non-negative units and uniqueness of product-day keys. It discards observations beyond the cutoff.
2. `_cohort()` uses the training period alone. It requires at least 56 calendar days from first purchase through training end, ranks eligible products by recorded training units and keeps up to 50. Product ID breaks volume ties. Choosing products using their test-period popularity would bias the comparison.
3. `forecast()` pivots those products into rows and dates into columns. At each forecast origin, it supplies the latest 180 calendar days to `_predict()`. Missing dates become zeros. Lag 7 now means seven days ago even if the SKU sold on only two days this month. The model skips training examples where the 28-day feature window would reach before first purchase.
4. `_predict()` compares three methods. `score()` calculates each set of validation and test errors. `_rows()` flattens the product-by-date arrays into records. `is_selected` marks the model chosen by validation MAE. If there are no eligible products, the metrics table stays empty.
5. The remaining observed products get a mean of the last 28 days, shortened to their age for new products. A never-ordered product gets no forecast. This keeps sparse products visible without pretending that the machine learning evaluation covered them.

**Exercise.** Consider two units on Friday and one on Monday for a product first seen on Friday. The four daily values are 2, 0, 0, 1. Its fallback rate is 3 ÷ 4 = 0.75. Averaging the two sales rows gives 1.5, twice the calendar-day rate. You can run this case in `tests/test_forecasting.py::test_cutoff_cold_start_and_zero_fill`.

### Compare three forecasts under the same conditions

| Model | Rule | Where it can fail |
| --- | --- | --- |
| `moving_average` | Take the last 28 calendar days' mean at the origin and hold it constant across the horizon. | A promotion or abrupt decrease in demand takes time to leave the window. |
| `seasonal_naive` | Repeat the final observed week in order, including for the second forecast week. | A one-off spike repeats. A quiet week predicts quiet weeks. |
| `random_forest` | Average predictions from 60 decision trees fitted to pooled product-days. Each tree has depth at most 10 and each leaf has at least five training examples. | Sparse sales and changing shopping patterns can defeat the learned rules. Errors from early forecast days can affect later days. |

A **decision tree** learns questions such as whether last week's average exceeds a threshold, then predicts the mean target in the final group, called a leaf. A **random forest** fits many trees using resampled training examples and averages their predictions. The fixed random seed 42 makes the experiment repeatable with the same dependencies and inputs. Pooling lets products share information, though the model cannot directly distinguish brands, prices or promotions.

Look at these lines from `_predict()`.

```python
active = (first_purchase <= panel.columns[i - LOOKBACK]).to_numpy()
if active.any():
    features.append(_features(values[active, :i], panel.columns[i]))
    targets.append(values[active, i])
```

The first line marks products old enough to have a complete window. The second skips empty batches. In line three, Python stops the slice `:i` **before** column i. The target in line four is the actual quantity in column i. Accidentally including that column among the inputs is **data leakage**, a shortcut that makes a historical score look better than a real prediction.

`_features()` collects seven numbers for each row. Three **lags** are units from 1, 7 and 14 days ago. Two **rolling averages** summarize the previous 7 and 28 days. Calendar weekday and month describe the date being forecast and are known in advance. Weekday follows the Python convention of Monday = 0 through Sunday = 6. The SQL calendar uses ISO values 1 through 7.

### Split in calendar order

| What happens | Information available | Dates being predicted |
| --- | --- | --- |
| Validate all models and select once | Through 1 August 2018 | 2 to 15 August |
| Refit and compare on untouched test outcomes | Through 15 August 2018 | 16 to 29 August |
| Refit for the historical planning scenario | Through 29 August 2018 | 30 August to 12 September |

Within a window all 14 forecasts are issued together. A daily update using actual test sales would answer an easier question. The forest inserts its own prediction into the next day's history. This is called **recursive forecasting**.

```python
recursive = values.copy()
for day in days:
    next_day = forest.predict(_features(recursive, day))
    recursive = np.column_stack((recursive, next_day))
```

The copy preserves the input for baseline calculations. The loop computes tomorrow's features, predicts each SKU, then appends that vector as a new column. The leakage test replaces two weeks of test quantities with 5,000 units per day and checks that validation and test predictions and model choices stay identical. Rerunning the final future forecast may change it because those quantities are then historical.

### Interpret the scores

For each product-day, let the error equal predicted units minus recorded units. The function `score()` pools all observations in a split.

| Metric | Calculation | Interpretation |
| --- | --- | --- |
| MAE | Sum of absolute errors ÷ observations | Typical absolute miss in units per product-day. Each error contributes linearly. |
| RMSE | Square root of the mean squared error | Larger misses have extra weight. Units are the same as the target. |
| WAPE | Sum of absolute errors ÷ sum of absolute actual units | Total absolute error relative to total volume. The stored ratio is multiplied by 100 for display. A zero denominator returns null. |

For actual quantities [1, 0, 3] and predictions [3, 0, 2], the errors are [2, 0, −1]. MAE is 3 ÷ 3 = 1. RMSE is √(5 ÷ 3) ≈ 1.291. WAPE is 3 ÷ 4 = 75%. This is the numerical test in `test_metrics_and_zero_volume`.

**Measured Olist results.** Each row covers the same 50 products and 14 days for that split, or 700 product-days. Values below are rounded.

| Window | Model | MAE | RMSE | WAPE |
| --- | --- | ---: | ---: | ---: |
| Validation | Moving average | 0.4250 | 0.7399 | 135.23% |
| Validation | Seasonal naïve | 0.5057 | 1.0784 | 160.91% |
| Validation | Random forest | 0.4267 | 0.7245 | 135.76% |
| Test | Moving average | 0.3364 | 0.5424 | 228.64% |
| Test | Seasonal naïve | 0.3243 | 0.7774 | 220.39% |
| Test | Random forest | 0.3789 | 0.5660 | 257.50% |

The moving average narrowly won validation MAE. The seasonal naïve method later had the lowest test MAE. The selection rule stays fixed. Switching because of the test results would turn the test into another tuning set. The forecast table contains 4,200 backtest rows and 461,314 future predictions for 32,951 products. Future actuals are null. Only the 50-product cohort was compared across all methods.

**Why is the percentage so high?** Only 69 of 700 test product-days recorded positive quantities. The moving average predicted 205.5 units against 103 actual units, with 235.5 units of absolute error. Overestimates for one SKU do not cancel underestimates for another. Dividing 235.5 by 103 produces 228.64%. This is an error ratio and can exceed 100%.

As a sanity check, always predicting zero would yield MAE of 103 ÷ 700 ≈ 0.1471 while missing every sale. This arithmetic illustrates how a sparse series can favor zeros. A low MAE alone cannot justify a purchasing policy. Evaluate shortage costs, holding costs and aggregate lead-time demand before operational use.

### Check the result at earlier dates

Across the full catalogue, observed purchase lines fell from 353 on 16 August to 16 on 29 August. A partial data window is one possible explanation. The dataset does not establish a cause. Run this independent check from the repository root with the full Olist export available.

```bash
python -m scripts.sensitivity
```

The script reads `data/processed/gold/fact_purchase_demand.csv` and writes `data/processed/sensitivity.csv`. It repeats a fixed 14-day protocol at three earlier month ends, building each cohort again from past data. It leaves the main model choice and database untouched. The file contains all 18 evaluations. These are the test results for the model selected on each validation window.

| Cutoff | Selected model | Predicted / actual units | MAE | RMSE | WAPE |
| --- | --- | ---: | ---: | ---: | ---: |
| 31 May 2018 | Random forest | 373.57 / 182 | 0.5298 | 0.9020 | 203.78% |
| 30 June 2018 | Seasonal naïve | 158 / 152 | 0.3514 | 0.8468 | 161.84% |
| 31 July 2018 | Moving average | 142 / 147 | 0.3434 | 0.6503 | 163.51% |

Even July's close aggregate total hides substantial mismatches across products and dates. The selected model changes, and percentage errors remain high. A sensible next experiment is a model for intermittent demand that estimates how often a sale occurs separately from how many units sell on a selling day, evaluated over many rolling cutoffs.

**Interview exercise.** Recalculate the scores from the stored rows. Group by model to keep the three predictions for each product-day separate. The filter excludes dates with no observed outcomes.

```sql
SELECT model, split, count(*) AS observations,
       avg(abs(predicted_units - actual_units)) AS mae,
       sqrt(avg(power(predicted_units - actual_units, 2))) AS rmse,
       sum(abs(predicted_units - actual_units)) / nullif(sum(actual_units), 0) AS wape
FROM gold.fact_forecast
WHERE split IN ('validation', 'test')
GROUP BY model, split
ORDER BY split, mae;
```

## Chapter 8. Inventory intelligence

### What is the planner deciding?

A planner balances the cost of holding extra goods against the risk of running short during the **lead time**, the interval between requesting stock and receiving it. Three different values drive the decision. **Safety stock** is a buffer against variation. The **reorder point** tells the planner when to act. The **order-up-to target** determines how much to buy if the trigger is reached.

Olist contains customer orders, with no warehouse stock ledger or inbound purchase history. The data in `src/inventory.py` is an explicit simulation. The historical demand calculations use the observed dataset, while the supplier assignments, receipts, stock balances and recommendations are hypothetical. This distinction also applies to the CSV exports, API responses and dashboard.

### Follow the inputs

`plan_inventory()` receives delivered demand from `gold.fact_daily_demand`, the catalogue, the cutoff, the forecast table and `service_z`. The default is 1.65. The function creates one inventory snapshot and one planning row per product, including products with insufficient information.

1. `_demand_stats()` uses at most the last 90 calendar days from the first delivered-sale purchase date. Days with no recorded deliveries attributed to purchases count as zero. A product with no delivered history has zero observed days and an undefined rate.
2. `_forecast_totals()` filters to selected future rows and checks for duplicate product-days, unknown IDs, date gaps, negative predictions and non-finite values. It sums each complete horizon. Missing predictions for a product yield no usable total.
3. `_suppliers()` generates six fictional vendors, labeled SIM-01 through SIM-06, with fixed promised lead times of 3, 5, 6, 8, 10 and 12 days. Each gets 12 simulated receipts. Order dates are ten days apart, starting 20 days before the snapshot and working backward. The arrival date differs from the promised date by a uniformly drawn integer between −2 and +4 days.
4. With NumPy seed 2026 and a sorted catalogue, the function randomly assigns one vendor per product. On-hand stock is drawn from zero through `ceil(4 × ADD × (lead + 7)) + 1` inclusive. A 25% draw sets on-order units to rounded-up mean lead-time demand, otherwise zero. Positive-demand products have a 5% chance of one backorder. Products without a rate use zero for generating these fictional balances only.
5. `recommend()` computes thresholds and status. `src/warehouse.py` checks the resulting safety stock and reorder points in SQL and reconciles the number of planning rows to the catalogue.

The seed makes results repeatable for the same catalogue and inputs. Adding or removing products can shift the random assignments. This is a single snapshot, with no stock ledger connecting receipts over time. Do not infer a supplier relationship from an Olist seller ID.

### Calculate a safe buffer

All demand rates here use units per day. All time inputs use calendar days.

| Quantity | Formula | Why it matters |
| --- | --- | --- |
| Average daily demand, ADD | Delivered units in window ÷ observed days | Estimates the typical daily outflow. |
| Daily sample standard deviation, σ | √((Σ units² − total units × ADD) ÷ (days − 1)) | Measures how scattered daily quantities are around their mean. |
| Safety stock, SS | Z × σ × √lead time | Buffers the estimated variation across multiple days. |
| Reorder point, ROP | ADD × lead time + SS | Covers expected consumption while waiting, plus the buffer. |
| Inventory position | On hand + already on order − backorders | Includes pending receipts and existing obligations. |
| Days remaining | On hand ÷ ADD | Shows physical cover today. It is undefined when ADD is zero. |
| Daily planning rate | Larger of ADD and forecast units ÷ horizon | Allows the forecast to raise the replenishment target. |
| Target | SS + daily planning rate × (lead time + 7) | Covers the lead time and one extra week of review time. |

A product with nine delivered units on one day and zero on the other 89 days has ADD = 9 ÷ 90 = 0.1. The sum of squares is 81. Its sample variance is (81 − 9 × 0.1) ÷ 89 = 0.9 and its standard deviation is about 0.949. The code counts empty days in the denominator without creating a row for each of them. `test_sparse_zero_days_reproducibility_and_simulation_flags` checks the result against a full 90-element NumPy array.

Why the square root? If daily demand deviations are independent with the same variance, the variances add across days. Over nine days, variance is nine times the daily variance and standard deviation is three times the daily standard deviation. A Z value of 1.65 corresponds approximately to a one-sided 95% normal quantile. That approximates the probability of avoiding a shortage over a replenishment cycle under the model assumptions. It provides no guaranteed percentage of units filled. Fixed lead times, normality and independent daily errors can all be poor assumptions for sparse, seasonal products.

### Decide when and how much to order

The following lines in `recommend()` separate the demand trigger from the purchasing target.

```python
safety = service_z * demand_std * math.sqrt(lead_time_days)
lead_demand = avg_daily_demand * lead_time_days
trigger = lead_demand + safety
daily_rate = max(avg_daily_demand, forecast_units / horizon)
target = safety + daily_rate * (lead_time_days + REVIEW_DAYS)
```

The first three lines use historical delivered sales. The last two also consider gross predicted order attempts. Taking the maximum is a conservative policy choice. It can overbuy when cancellations are frequent or demand is falling. Forecast growth increases the order size after a trigger and does not by itself advance the trigger.

| Check in priority order | Status | Suggested order |
| --- | --- | --- |
| Fewer than 28 observed days, missing usable forecast, invalid demand statistics or missing or non-positive lead time | `insufficient_data` | Null. Investigate before deciding. |
| Position below expected lead-time demand, or position at most zero with a positive daily rate | `critical` | Round target minus position up to a whole unit. |
| Remaining position at or below ROP with a positive daily rate | `reorder_soon` | Apply the same rounding rule. |
| Position above twice the target | `excess` | Zero. Review open orders and slower sellers. |
| Every other usable position | `healthy` | Zero. Continue monitoring. |

At exact equality with mean lead-time demand, a positive-rate product enters `reorder_soon`. A negative position is possible when obligations exceed stock and pending receipts. Invalid physical stock or invalid service parameters raise a validation error. A null suggested order means the rule withheld a decision. A zero is an actual decision to skip replenishment.

### Work through a hand calculation

This teaching example is executed by `tests/test_inventory.py::test_manual_example_and_forecast_buffer`. Assume 900 units sold over 90 days, a daily sample standard deviation of 4, a nine-day lead, a 14-day forecast of 168 units, 50 on hand, 35 on order and five backorders.

1. ADD = 900 ÷ 90 = 10 units/day. On-hand cover = 50 ÷ 10 = five days.
2. SS = 1.65 × 4 × √9 = 19.8 units. ROP = 10 × 9 + 19.8 = 109.8.
3. Position = 50 + 35 − 5 = 80. Since 80 is below the expected 90 units of lead-time consumption, status is critical.
4. The forecast rate is 168 ÷ 14 = 12. The larger of 10 and 12 is 12.
5. Target = 19.8 + 12 × (9 + 7) = 211.8. The suggested quantity is the ceiling of 211.8 − 80, or **132 units**.

Run the calculation independently from the project root.

```python
from src.inventory import recommend

plan = recommend(90, 10, 4, 168, 14, 9, 50, 80)
assert plan["stock_status"] == "critical"
assert plan["reorder_quantity"] == 132
```

Change the final argument to 110. The position is now just above the trigger. The rule returns healthy and zero. Add `service_z=2` to that call. Safety stock rises to 24 and the trigger rises to 114, moving the product into `reorder_soon`.

### Reconcile the Olist-based simulation

At the 29 August 2018 cutoff the 32,951 catalogue products produced these results with the default settings.

| Status | Products | Simulated units suggested |
| --- | ---: | ---: |
| Critical | 1,813 | 2,990 |
| Reorder soon | 580 | 900 |
| Healthy | 14,075 | 0 |
| Excess | 13,871 | 0 |
| Insufficient data | 2,612 | Withheld |
| **Total** | **32,951** | **3,890** |

Inspect one actual output row by joining on both the product ID and the snapshot date.

```sql
SELECT i.product_id, i.supplier_id, i.inventory_position,
       r.avg_daily_demand, r.demand_std, r.forecast_units,
       r.lead_time_days, r.reorder_point, r.stock_status, r.reorder_quantity
FROM gold.fact_inventory_snapshot AS i
JOIN gold.fact_replenishment AS r USING (product_id, snapshot_date)
WHERE i.product_id = '2b4609f8948be18874494203496bc318';
```

This product recorded 30 delivered units across 90 calendar days. Simulated supplier SIM-06 has a 12-day lead. Its simulated position of two falls short of expected lead-time demand of four. The safety buffer is about 3.53. The 14-day forecast of 3.5 units implies 0.25 per day, so the plan uses the historical ⅓ unit per day. The target is 3.53 + 19 ÷ 3 ≈ 9.87. Subtract two and round up to get eight units.

**Interview exercise.** Why check supplier performance separately? In the simulated receipts, SIM-06 averaged about 14.08 days with nine of twelve deliveries late. The replenishment calculation uses the promised 12 days. If this were an actual procurement system, compare promised and observed lead times over a longer sample, check the timing of open receipts and include lead-time variation. First obtain physical counts, supplier agreements, pack sizes, stockout history and explicit cost assumptions. Only then could a planner evaluate savings or real shortage risk.

## Chapter 9. FastAPI and REST APIs

### Follow one request from a browser to PostgreSQL

An **API** is an agreement about what one program can ask another program to do, what data it must send, and what response it can expect. Here the browser needs a list of products. It should not need a database password, SQL driver or knowledge of warehouse joins. The browser requests a URL, FastAPI runs a known query and a JSON response carries the result back.

**REST** is an architectural style that organizes interactions around resources addressed by URLs. Each request carries its own inputs. An HTTP method describes the action. GET reads data, POST commonly submits a new resource, PATCH changes part of one, and DELETE removes one. This application exposes only GET operations. Clicking a recommendation can never place a purchase order.

After publishing a warehouse run, start the native server from the repository root in the active Python environment. If Compose has already started the API, use that existing server.

```bash
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/), [Swagger UI](http://127.0.0.1:8000/docs) or [the OpenAPI contract](http://127.0.0.1:8000/openapi.json). The explorer is an interactive client. Expand a route, choose **Try it out**, set its inputs and select **Execute**. The first request to try is `GET /health`. Check the source, cutoff and loading timestamp before quoting any number. The cutoff is historical. Loading a batch today does not make its sales current.

FastAPI discovers `app` in [api/main.py](../api/main.py). The following lines define the product route.

```python
@app.get("/products", tags=["Catalog"])
def products(
    db: Database,
    q: Search = "",
    category: Category = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> s.Page[s.Product]:
    """Browse the catalog, including products without delivered sales."""
    query = sql.SQL("SELECT * FROM gold.dim_product ") + PRODUCT_FILTER
    result = page(db, query, sql.SQL("product_id"), limit, offset, {"category": category, "q": q})
    return s.Page[s.Product](**result)
```

1. The decorator registers a GET handler. The Catalog tag groups the route in Swagger.
2. `db` is a dependency. FastAPI calls `snapshot()` and passes the resulting connection and metadata to the function. A client cannot supply a connection through the URL.
3. The next four parameters are query inputs. `Limit` is an integer constrained to 1–200. The default 25 caps the page size. Offset 0 starts at the first row and offset 25 starts at the twenty-sixth. The search string matches part of an ID or category without regard to case. The separate category filter requires an exact name.
4. `sql.SQL` combines constant SQL fragments. In `PRODUCT_FILTER`, placeholders like `%(q)s` refer to values passed separately to the driver. This keeps user text out of the SQL grammar. A sort field is selected from a fixed set of expressions. A free-form SQL fragment from a URL would be unsafe.
5. The helper `page()` counts matching records before applying the limit and offset. A stable order prevents a tied row from moving unpredictably between pages. Requesting a page past the end returns an empty list and the correct total.
6. Python's `**result` unpacks the dictionary into named arguments. [api/schemas.py](../api/schemas.py) contains the Pydantic response models. A model describes fields, types and optional values. A `Page[Product]` has a list of product objects. Pydantic checks the result before FastAPI serializes dates, numbers and nested objects into JSON.

### How the connection works

`src/config.py::database_url` resolves the connection string from private environment variables. `src/db.py::connect` normally uses psycopg, the PostgreSQL driver. The optional embedded verification path also accepts the same query calls. In `api/main.py::snapshot`, a context manager opens the session. `dict_row` gives each returned value a column name. These SQL lines execute before the business query.

```python
conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
conn.execute("SET LOCAL statement_timeout = '20s'")
row = conn.execute("SELECT * FROM gold.run_info LIMIT 1").fetchone()
```

A read-only transaction prevents accidental writes in the request. Repeatable read keeps the count and page within the same database snapshot. The timeout bounds the time of each statement. Reading `run_info` establishes the source and settings. The dependency yields the object to the route and then the context manager closes the connection. Two separate HTTP requests can still see different publications. Compare `meta.loaded_at` when reconciling multiple responses. The portable dashboard builder checks this before saving.

### All nine data routes

| GET route and handler | Try this query | How to read the response |
| --- | --- | --- |
| `/health` · `health` | No inputs | A database connection and a published metadata row are available. Readiness checks do not rerun warehouse reconciliation. |
| `/products` · `products` | `?q=toys&limit=5` | Browse even unsold products. A missing product weight is JSON null. |
| `/analytics/overview` · `overview` | No inputs | Full-run delivered sales, average delivery duration, late percentage, category totals, state totals and up to ten leading sellers. |
| `/analytics/product-performance` · `product_performance` | `?sort=slow&limit=5` | Use top, slow or revenue. The slow end includes catalog items without a delivered sale. The other filters match the catalog route. |
| `/analytics/sales-trends` · `sales_trends` | `?grain=day&start=2018-08-01&end=2018-08-07` | Returns days or months with delivered sales. Both boundaries are inclusive. A partial month counts only purchases inside the supplied range. |
| `/forecast/{product_id}` · `forecast` | `/forecast/SKU-001?history_days=30` in demo mode | One SKU's gross history, backtest predictions when available, and future predictions. Metrics cover the evaluation cohort. History accepts 1–730 days and starts no earlier than the first purchase. |
| `/inventory/status` · `inventory_status` | `?status=critical&limit=10` | Counts, quantities and simulated stock details. Status accepts critical, reorder_soon, healthy, excess or insufficient_data. Search with q. |
| `/inventory/recommendations` · `recommendations` | `?limit=10` | Uses the same filters and `stock_rows()` helper, retaining only positive order quantities. Summary counts cover all matching products across pages. |
| `/suppliers/performance` · `supplier_performance` | `?limit=6` | Each simulated vendor's planned lead time, observed mean, receipts and late percentage. The highest late rate appears first. |

Every paginated route returns `total`, `limit`, `offset` and `items`. For inventory, a status absent from `status_counts` has zero matches. For demand forecasts, `actual_units` is null for future dates. A known product with no purchase history can have empty lists. An unknown product produces a 404.

### Run a reproducible mini-investigation

The following values were obtained from the synthetic demo generated by `src/demo.py` with horizon 14 and service factor 1.65. They are separate from the Olist results. The responses below show selected fields to keep them readable.

```bash
curl -fsS 'http://127.0.0.1:8000/products?limit=1'
curl -fsS 'http://127.0.0.1:8000/inventory/status?status=critical&limit=1'
curl -fsS 'http://127.0.0.1:8000/forecast/SKU-001?history_days=1'
```

The catalog query returns 14 matches. Its first row is a 150 g product.

```json
{
  "total": 14,
  "limit": 1,
  "offset": 0,
  "items": [
    {
      "product_id": "SKU-001",
      "category_id": "esporte_lazer",
      "category_name": "sports_leisure",
      "weight_g": 150.0
    }
  ]
}
```

The second query returns one critical SKU. This excerpt comes from `items[0]`.

```json
{
  "product_id": "SKU-001",
  "on_hand": 8,
  "inventory_position": 8,
  "avg_daily_demand": 1.2,
  "lead_time_days": 10,
  "reorder_point": 17.65118064625696,
  "reorder_quantity": 19,
  "stock_status": "critical",
  "is_simulated": true
}
```

Ten days of average demand require 12 units before safety stock. The position is only eight. The third query shows one gross purchase unit on 29 August 2018. Its last future row is shown below.

```json
{
  "forecast_date": "2018-09-12",
  "model": "moving_average",
  "split": "future",
  "predicted_units": 1.1785714285714286,
  "actual_units": null,
  "is_selected": true
}
```

For the Olist run, discover the real product ID with `/analytics/product-performance?sort=top&limit=1` and substitute that ID in the path. Do not query a demo ID against Olist and interpret the 404 as a missing forecast.

### Debug with HTTP status codes

| Code | Meaning in this project | Next check |
| --- | --- | --- |
| 200 | The request succeeded. | Read the metadata and units. A valid filter may return zero rows. |
| 404 | Unknown route or SKU. | Check spelling and look up the product in the active catalog. |
| 405 | Unsupported HTTP method. | Use GET. The service has no write routes. |
| 422 | Invalid query or path input. | Try `limit=0`, an invalid stock status or reversed dates against a ready warehouse. |
| 503 | The database, configuration or published warehouse is unavailable. | Check PostgreSQL, environment configuration and pipeline logs. Private connection details stay out of public error bodies. |

Run `python -m pytest -q tests/test_api.py` with the disposable test database configured for integration coverage. The tests verify validation, a sanitized failure, overview reconciliation, pagination, forecast boundaries and simulation flags. **Interview point.** This service opens a connection per request and has no authentication. Keep it local. A shared deployment would need restricted database roles, authentication, connection pooling and monitoring.

## Chapter 10. Power BI and the five dashboard pages

### Understand the report before building it

A report converts a business question into a visual decision. A **card** shows one number. A **slicer** selects the rows in scope. A **line chart** shows change over time, a **bar chart** compares groups, and a **matrix** lets a reader inspect figures by several dimensions. The browser dashboard uses JavaScript to read API responses. The Power BI project imports Gold directly so that a user can build a full semantic model without fetching paginated JSON.

Use [the Power BI build instructions](../dashboard/POWER_BI.md) for all 17 tables, exact relationships, visual positions, interactions and the final reconciliation checklist. The editable PBIP includes [a CSV loading function](../dashboard/Gold.pq), [DAX measures](../dashboard/measures.dax) and [a color theme](../dashboard/theme.json). For the fastest start, open `dashboard/powerbi/SupplyChainIQ.pbip` in Power BI Desktop, set `GoldFolder` and refresh. The next steps explain how to recreate its components manually.

1. With PostgreSQL running, use **Get data → PostgreSQL database** and import the Gold tables. Alternatively use `data/processed/gold` from a completed run. The latter works without a database connection. Set the text parameter `GoldFolder` to the extracted folder and paste `Gold.pq` into a blank query named `Gold`. Each table query calls that function, for example `= Gold("fact_order_items")`.
2. **Power Query** prepares data at refresh time. The function promotes the first CSV row into column names, restores missing values, recognizes both PostgreSQL and Python Boolean spellings, and converts numeric and date columns explicitly. A ZIP prefix must remain text or the value 01001 becomes 1001.
3. In Model view, create single-direction relationships from dimensions to facts. For example, one `dim_product.product_id` filters many `fact_order_items.product_id` rows. The category dimension filters the product dimension. The date dimension filters sales by purchase date, forecasts by forecast date and supplier deliveries by receipt date. Use the date column itself for axes. Sort month labels by the actual month-start date.
4. Leave `forecast_metrics` and `run_info` disconnected. They describe the evaluation cohort and the complete published run. Connecting a SKU slicer to a score pooled across 50 products would imply a level of precision the model never computed.
5. Paste named expressions from the DAX file one by one as measures. Import the theme. Add a visible source card to every page. Refresh after a successful batch and confirm all source labels match the active run.

### DAX and filter context

**DAX** is the formula language used by Power BI measures. A measure recalculates for the active filters. The same Revenue expression can show all sales, a state or a category depending on the visual. A calculated column instead stores a result for each row at refresh. These measures come directly from the kit.

```dax
Revenue =
SUM(fact_order_items[price])

Orders =
DISTINCTCOUNT(fact_order_items[order_id])

Average order value =
DIVIDE([Revenue], [Orders])
```

SUM adds delivered item prices and excludes freight. DISTINCTCOUNT counts one basket once even when it has several lines. DIVIDE returns blank if there is no denominator. In the demo, R$30,812.64 divided by 844 delivered orders gives R$36.51 rounded. Counting the 1,111 item rows as orders would answer a different question. An order spanning two categories appears once within each category. The grand total recalculates distinct orders across both, so category order counts need not add to the grand total.

```dax
Future units =
CALCULATE(
    SUM(fact_forecast[predicted_units]),
    fact_forecast[split] = "future",
    fact_forecast[is_selected] = TRUE()
)
```

CALCULATE changes the active filters for the expression inside it. The two conditions keep only the selected future path. Summing all model rows would mix backtests and future predictions. Apply the same reasoning to observed backtest units, which repeat once for each tested model. The supplied Backtest actual measure keeps one selected row per product and date.

### Read the five pages like an analyst

| Page | How to investigate | Mistake to avoid |
| --- | --- | --- |
| Executive Overview | Read Revenue, Orders, Units sold and Average order value together. Use the month line to locate a change, category bars to find contributors and the state matrix to check average delivery days and late rates. Use date and state slicers. | The last month ends at the dataset cutoff. A lower total in a partial month does not establish a slowdown. |
| Product Analytics | Compare the cards for revenue, orders, sold units and delivered demand. Use the product and category slicers, the two ranked tables, daily demand line and category bars. Inspect a slow SKU's first sale before reducing purchases. | A row with zero delivered units does not prove stock was available. A dense rank includes ties. |
| Demand Forecast | Choose a product. Inspect gross history, the future line and the selected model's holdout predictions. Read Future units, then compare MAE, RMSE and WAPE in the matrix across models and windows. Use the model and split slicers for the cohort cards. | The sales pages count delivered items. This page uses gross purchases including later cancellations. WAPE can exceed 100%. |
| Inventory Intelligence | Use the status bars, stock count, critical count, reorder-soon count and Buy units card to size the queue. Filter by product, category or status and inspect the action matrix for position, on-hand units, safety stock, reorder point and days remaining. | Position already includes incoming supply and subtracts backorders. Do not subtract incoming supply twice. Simulated recommendations do not authorize spending. |
| Supplier Performance | Slice by receipt date and supplier. Compare total receipts, mean lead time, late count and late rate. Planned versus observed lead-time columns reveal the size of delays. The rate chart and table reveal frequency and sample size. | A vendor with a short average lead time can still miss a tighter promise. These suppliers are fictional and separate from sellers. |

### Check a real publication

On the historical Olist run, the unfiltered Revenue card should show **R$13,221,498.11** with **96,478 orders** and **110,197 units**. The average order value rounds to **R$137.04**. Use `SELECT * FROM gold.v_overview` or `GET /analytics/overview` to compare against your own run. The API gives late percentages on a 0–100 scale. A DAX ratio of approximately 0.06773 is displayed as 6.77%. A raw SQL value of 6.77 must not be multiplied by 100 a second time.

Use [the local dashboard](http://127.0.0.1:8000/) to cross-check the workflow without Power BI. In Products, open an ID to see its forecasts. In Inventory, choose **Replenishments only** for positive recommendations. CSV buttons export exactly the labeled table or page. For an offline rehearsal, run `python -m dashboard.build_offline dist/SupplyChainIQ.html` against a published warehouse, then open the resulting file. It captures complete overview aggregates, monthly data and supplier scores, plus the first 12 rows of each ranking or stock filter and forecasts for those products. It cannot run new warehouse queries.

**Interview exercise.** Explain why the source card and single-direction relationships matter. A source card makes a simulated purchase scenario visibly different from historical customer orders. Single-direction filters let one product selection reach several facts independently without multiplying order lines, forecasts and inventory snapshots together.

## Chapter 11. Testing and code quality

### Build confidence from the smallest example upward

A **unit test** gives one function small, known inputs. An **integration test** checks that components agree about meaning, schema and behavior. You need both. A correct safety-stock formula can still produce wrong totals if a join sends it three copies of the same sale.

Pytest discovers files whose names begin with `test_` and runs the functions beginning with `test_`. An assertion describes an outcome that must hold. Open `tests/test_inventory.py`.

```python
plan = recommend(90, 10, 4, 168, 14, 9, 50, 80)
assert plan["safety_stock"] == pytest.approx(19.8)
assert plan["reorder_point"] == pytest.approx(109.8)
assert plan["days_remaining"] == 5
assert plan["reorder_quantity"] == 132
assert plan["stock_status"] == "critical"
```

This excerpt from `test_manual_example_and_forecast_buffer` supplies known rates and balances from Chapter 8. `approx` allows for tiny floating-point differences. Units to purchase and the status label must match exactly. If you change the ordering buffer or the Z value, first work out the expected change by hand. Copying an implementation's answer into a test would miss the original error.

A **fixture** is a reusable test input or setup step. `inputs` in `tests/test_ingestion.py` creates nine small files in a temporary directory supplied by Pytest. The `warehouse` fixture in `tests/conftest.py` builds a complete demo snapshot once per test session. Its environment override expires when the session ends. It accepts a dedicated PostgreSQL database whose name ends with `_test` or the specific embedded test option shown below. Never point tests at a real warehouse.

| Test file | What to follow | Mistake it catches |
| --- | --- | --- |
| `test_demo.py` | Generate twice, compare bytes and sum split payments | An unstable seed or accidental overwrite |
| `test_ingestion.py` | Change a header, time, price or child ID | A malformed export passing into Silver |
| `test_forecasting.py` | Replace the last 14 actuals with 5,000 units | Leakage if earlier predictions change as a result |
| `test_inventory.py` | Vary position and missing lead time, compare sample variance to a dense calendar | Rounding before comparison, skipping zero days, ordering with missing evidence |
| `test_warehouse.py` | Run twice, deliberately fail an audit, inspect the previous metadata | Duplicate refreshes and partial publication |
| `test_api.py` | Request JSON, compare totals, check filters, redact errors, validate Power BI references and capture an offline dashboard | Broken contracts between SQL, API and display code |
| `dashboard/test_web.mjs` | Supply a saved response set to a small JavaScript DOM substitute | Broken controls, missing months and malformed SVG coordinates |

### Practice locally

```bash
python -m pytest -q
python -m pytest -q tests/test_inventory.py
python -m pytest -q -k leak
python -m ruff check .
python -m ruff format --check .
```

Use `-k leak` to select `test_test_period_actuals_cannot_leak_into_predictions`. With no `TEST_DATABASE_URL` the database-dependent tests skip. A skip is an unexecuted test. For a full embedded run, install the optional package once with `npm install` and run the following in a POSIX shell. For PowerShell, set `$env:TEST_DATABASE_URL = "pglite://test"` before invoking Pytest.

```bash
TEST_DATABASE_URL=pglite://test python -m pytest -q
node dashboard/test_web.mjs preview/SupplyChainIQ.html
```

For the PostgreSQL server path, create a separate empty test database and supply its DSN through `TEST_DATABASE_URL`. The GitHub Actions definition creates an isolated PostgreSQL 16 service and also defines a Compose smoke test. The [workflow history](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml) records each revision separately.

**Ruff** checks imports, common mistakes and formatting. `pyproject.toml` selects the checks and line length. `ruff check . --fix` applies supported automatic fixes, and `ruff format .` rewrites formatting. Review the diff afterward. Linting cannot tell you if revenue includes freight or whether a forecasting target leaked.

**Verification result.** The delivery run passed 74 Pytest tests with zero failures and zero skips using embedded PostgreSQL. Starlette issued one deprecation warning about the current TestClient HTTP transport. Track that dependency during upgrades. Four JavaScript checks passed on the Olist export. Those checks use a DOM substitute. The Docker job also captures desktop and mobile Chrome screenshots. Review the native Power BI report separately in Desktop.

**Exercise.** Follow `test_rollback_protects_published_snapshot`. A replacement audit function intentionally fails after the data load. The test checks the old timestamp and count and verifies there is no new processed folder. Explain why checking for an exception alone would be a weaker test.

## Chapter 12. Docker and the local stack

### How the three services fit together

An **image** is a packaged filesystem with the program and its dependencies. A **container** is a running or stopped instance of an image. A **volume** keeps data independently of a container. **Compose** reads `docker-compose.yml` to create the network, start containers in order and wire up the data directories. These choices let a reviewer run the project without installing PostgreSQL, Pandas or scikit-learn on their laptop.

| Service | What runs | When it is ready |
| --- | --- | --- |
| `db` | PostgreSQL 16, storing its files in the named `warehouse` volume | `pg_isready` says the server is accepting connections. This alone says nothing about published tables. |
| `pipeline` | `python -m src.pipeline`, using the mounted `data` folder | Starts after database readiness. Exit code 0 means the batch finished. A stopped pipeline is expected. |
| `api` | Uvicorn running `api.main:app` | Starts after a successful batch. The HTTP probe on `/health` reads `gold.run_info`, checking that a data snapshot exists. |

Read the `Dockerfile` from top to bottom. `FROM` starts with Python 3.11 on a slim Debian base. `WORKDIR` sets the current directory to `/app`. Copying `requirements.txt` before source code lets Docker reuse the dependency layer when only a query changes. The next `COPY` instructions add the modules, SQL and browser assets. `USER` selects a non-root identity. `CMD` starts the API by default. Compose overrides that command for the batch service. `.dockerignore` keeps raw data, private settings and local packages out of the build context.

### First run

From the repository root, with Docker running, start **one** mode. For a synthetic demonstration in a clean checkout without existing Olist exports, use the commands below in a POSIX shell. The first image build still needs package and image downloads.

```bash
python scripts/configure.py
DATA_MODE=demo docker compose config --quiet
DATA_MODE=demo docker compose up --build -d
docker compose ps -a
docker compose logs --tail 40 pipeline
curl -fsS http://127.0.0.1:8000/health
```

In PowerShell set `$env:DATA_MODE = "demo"` before running the Compose commands without their inline prefix. In the health JSON confirm `meta.source` equals `demo`. Open the dashboard at [localhost](http://127.0.0.1:8000/) and try [Swagger UI](http://127.0.0.1:8000/docs).

For Olist, extract the nine CSVs to `data/raw`. Use `DATA_MODE=olist docker compose up --build -d` and confirm that the new health response identifies `olist`. A successful Olist load replaces the active demo results. The reverse direction is blocked by `src/warehouse.py`. If you already have an Olist warehouse, run the demo from a separate checkout with a different Compose project name, data directory and host ports. Keep exports you want to compare in a separate directory. A shell prefix applies only to its own command. Set `DATA_MODE` in your private `.env` if you want to keep using demo mode.

### Connections, persistence and repeat runs

The configuration script generates a private password once. It leaves an existing `.env` untouched. On Unix, `LOCAL_UID` and `LOCAL_GID` allow the pipeline to write as the owner of the mounted data folder. The source subfolder is mounted read-only. Check those IDs and the host directory owner if export writes fail. Avoid posting a full Compose configuration because it resolves secrets. Use `config --quiet` for validation.

Inside Compose, `src/config.py` connects to `db` on port 5432. From your laptop use `127.0.0.1` on port 5434 by default. The port mapping is restricted to the local machine. A native Python `DATABASE_URL` override stays outside the containers. Changes to `POSTGRES_PASSWORD` in the environment will not rotate an account already initialized in the database volume.

```bash
# With the database running, refresh the active data and inspect the row count.
DATA_MODE=olist docker compose run --rm pipeline
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM gold.fact_orders"'
docker compose down
```

`down` removes the containers and their network. The named database volume and host CSV files persist. Removing the volume destroys its database, so use ordinary `down` for a routine stop. The GitHub Actions smoke job removes its own disposable volume. It runs separately from the automated PostgreSQL tests.

**Interview exercise.** Explain why the API waits for two events. A fresh database can accept connections while the warehouse is still empty. A successful pipeline exit provides the second signal. A failed batch blocks a fresh API start, so first inspect the pipeline logs and the input directory. A successful Compose configuration check validates the service definitions only. A complete runtime check includes building, loading, checking health and reading real responses.

## Chapter 13. One checkout through the entire system

### 1. Find the original event

Use the Olist run and default settings. The exercise tracks product `2b4609f8948be18874494203496bc318`, a 250 g item in `beleza_saude`. One of its purchases was `9a2176942821e355e4ff9dc4a8e96a07`. Start at the root and print just this order.

```python
import pandas as pd
from src.config import DATA
from src.ingestion import read_raw
from src.contract import filename

key = "9a2176942821e355e4ff9dc4a8e96a07"
for name in ["orders", "order_items", "order_payments"]:
    raw = read_raw(name, DATA / "raw" / filename(name))
    print(raw.loc[raw.order_id.eq(key)].to_string(index=False))
```

There is one item with line number 1, price R$89.90, freight R$0.00 and one debit-card payment of R$89.90. The purchase occurred on 27 August 2018 at 16:12:22. It was received on 29 August at 20:38:40, before the estimated date of 31 August. The zero freight makes this example especially simple. Do not generalize equal payment and merchandise revenue to every order.

### 2. Compare the layers

`paths_for()` resolves the files. `stage()` checks the columns, order key, product and seller references and parses the timestamps. `warehouse.build_sales()` calls `load()` for both representations. Look up the same key after a full run.

```sql
SELECT order_id, order_item_id, price, pg_typeof(price)::text AS kind
FROM bronze.order_items WHERE order_id='9a2176942821e355e4ff9dc4a8e96a07';

SELECT order_id, order_item_id, price, pg_typeof(price)::text AS kind
FROM silver.order_items WHERE order_id='9a2176942821e355e4ff9dc4a8e96a07';

SELECT o.purchase_date, o.delivered_date, o.delivery_days, o.is_late,
       i.product_id, p.category_name, i.price
FROM gold.fact_orders o
JOIN gold.fact_order_items i USING(order_id)
JOIN gold.dim_product p USING(product_id)
WHERE o.order_id='9a2176942821e355e4ff9dc4a8e96a07';
```

Bronze price is text, Silver price is numeric, and Gold attaches the translated `health_beauty` category. The order took 2.18493 days. `is_late` is false. The line adds one unit and R$89.90 to both the delivered daily and monthly rollups. It also adds one gross requested unit, because the order was placed before the cutoff.

### 3. Reconcile this product

```sql
SELECT * FROM gold.v_product_performance
WHERE product_id='2b4609f8948be18874494203496bc318';

SELECT * FROM gold.fact_monthly_demand
WHERE product_id='2b4609f8948be18874494203496bc318'
  AND month_start >= DATE '2018-06-01'
ORDER BY month_start;
```

Across the full extract the SKU has **255 delivered units in 254 orders**, worth R$22,277.27. June contributes 13 units, July 10 and the partial August seven. Those 30 units span the 90-day inventory window, 1 June to 29 August inclusive. One purchase influences the result without determining it on its own.

### 4. Check what the forecast knew

`forecast()` evaluates its training-selected cohort. The August 27 order is **inside the test window**. It is counted as a target for that evaluation and cannot appear in the features used on August 15 to predict the next 14 days. The final refit on August 29 can use it.

```sql
SELECT split, model, count(*) AS days,
       sum(actual_units) AS observed, sum(predicted_units) AS predicted
FROM gold.fact_forecast
WHERE product_id='2b4609f8948be18874494203496bc318' AND is_selected
GROUP BY split,model ORDER BY split;
```

| Window | Actual gross units | Moving-average forecast |
| --- | ---: | ---: |
| Validation | 2 | 5.0 |
| Test | 5 | 3.5 |
| Future | Unknown | 3.5 |

The next 14 days are 30 August to 12 September 2018. Seven units in the last 28 calendar days imply 0.25 a day. Multiplying by 14 yields 3.5 expected units. The exercise reconstructs a historical forecast. Newer real sales were never supplied for this horizon.

### 5. Follow the planning rule

`_demand_stats()` finds a delivered rate of 30/90 and a sample standard deviation of about 0.61808. The scenario assigns simulated vendor SIM-06 and a 12-day lead. Its opening balance is two on hand, zero on order and zero backorders.

| Step | Calculation | Result |
| --- | --- | ---: |
| Position | 2 + 0 − 0 | 2 units |
| Days of cover | 2 ÷ (30/90) | 6 days |
| Lead-time consumption | 12 × 30/90 | 4 units |
| Safety stock | 1.65 × 0.61808 × √12 | 3.5328 units |
| Reorder point | 4 + 3.5328 | 7.5328 units |
| Order-up-to target | 3.5328 + 19 × max(30/90, 3.5/14) | 9.8661 units |
| Suggested quantity | Ceiling of 9.8661 − 2 | **8 units** |

`recommend()` marks the product critical because the position is below four. A 3.5-unit forecast can lead to an eight-unit order because the policy covers a longer period, uses the higher daily rate and adds safety stock. The balance and vendor are simulated. The result is a worked scenario.

### 6. Reach the business user

```bash
curl -fsS 'http://127.0.0.1:8000/analytics/product-performance?q=2b4609f8948be18874494203496bc318'
curl -fsS 'http://127.0.0.1:8000/forecast/2b4609f8948be18874494203496bc318'
curl -fsS 'http://127.0.0.1:8000/inventory/recommendations?q=2b4609f8948be18874494203496bc318'
```

In `api/main.py`, `product_performance()` reads the SKU view, `forecast()` reads persisted predictions and `stock_rows()` joins the scenario tables. Check `is_simulated`, `inventory_position` and `reorder_quantity`. The HTTP handler does not train a fresh model when you click.

In the saved HTML, select **Inventory**, locate the product by its first eight characters `2b4609f8` and open the product ID. In the complete API dashboard, searching the ID also works. In Power BI, filter `dim_product[product_id]` to the full ID. The Product page should show 255 delivered units and the planning table should show two on hand and eight recommended. Filter the future measure to the full horizon and expect 3.5. If results differ, compare data source, load timestamp, date filters, table relationships and selection flags in that order.

**Try a counterfactual.** Keep the same stock, rates and forecast but reduce the simulated lead time to three days. Expected consumption falls to one unit and safety stock to about 1.77. A position of two exceeds expected consumption yet falls below the reorder point. The classification changes to `reorder_soon` and the order becomes four units. Use `recommend(90, 30/90, 0.61808, 3.5, 14, 3, 2, 2)` to check.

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

## Chapter 15. Project presentation

### Prepare for the interview

Use these as rehearsal scripts. Adapt them to what you personally reviewed, changed and ran. Acknowledge assistance accurately. Show a result you can reproduce. Avoid claiming a warehouse deployment, a reduction in stockouts or a financial return.

### A one-minute explanation

> SupplyChainIQ starts with a buyer's question. Can we tell whether to order more of a product from customer sales alone? I used the Olist marketplace data to explore that question. The pipeline reads nine CSVs, validates the relationships and builds a PostgreSQL warehouse. There were 96,478 delivered orders worth about 13.22 million Brazilian reais in merchandise.
>
> I separated checkout requests from fulfilled sales so the forecast would not look ahead to delivery outcomes. I compared a moving average, a weekly baseline and a random forest. Even on the busiest products, the errors were too high to justify automatic buying.
>
> Olist has no actual warehouse balances. I used clearly labeled simulated stock and suppliers to show how safety stock, lead time and incoming orders change a recommendation. Through FastAPI and the dashboard, I can trace an individual purchase back to the data and explain why a proposed order needs review.

### A two-minute walkthrough

**Opening, 0 to 25 seconds.** Open Overview. “For a buyer, high sales and a need to reorder are two separate questions. This project measures what we know and highlights what we would still need to collect. It processes about 1.55 million input rows. The most important design decision was choosing the right unit of observation. A single checkout can have many items, payment records and reviews.”

**Data, 25 to 55 seconds.** Show the example in Chapter 2. “This checkout has two identical items and two payments. If I joined every line to every payment I would produce four rows. Instead I aggregate the items by order and summarize payments separately. The delivered sales measure reconciles across item, order and monthly data. I retain orders with missing delivery timestamps in revenue and exclude them from measures that need receipt times.”

**Model, 55 to 85 seconds.** Open Forecast. “Predicting checkout units avoids relying on final delivery status. I reserve two fourteen-day periods in chronological order. The moving average narrowly wins validation. On the untouched test window, its mean absolute error is 0.336 units per product-day. That sounds small until we examine the denominator. The 700 observations have just 103 requested units. Absolute errors amount to more than twice that volume. Earlier dates also have large errors. I would test longer planning intervals and intermittent-demand methods before using this operationally.”

**Decision, 85 to 120 seconds.** Open Inventory and find `2b4609f8`. “The historical rate is one unit every three days. A simulated supplier takes twelve days and only two units are available. The rule flags this as critical and suggests eight units. I can show the formula, change the assumed lead time and explain why the result moves. Real purchasing would require confirmed balances and receipts, costs, lost demand and a separate approval process. My main result is a reproducible path from an individual order to an inspectable recommendation.”

### Explain your implementation choices

| Interview topic | What to show on screen | Why the choice matters |
| --- | --- | --- |
| Python and Pandas | `stage()` and a small failed-ingestion test | File checks and text cleanup are straightforward to inspect. |
| SQL engineering | `sql/04_transform.sql` and the independent checks in `warehouse.audit()` | Joins and grouped totals remain queryable. One sales definition feeds all clients. |
| Model design | `_cohort()` and `_predict()` | A fixed training cohort and recursive predictions are fairer than random splits. |
| Inventory policy | `recommend()` and the Chapter 13 example | Clear inputs let a planner question assumptions. |
| Serving | `api/main.py` and Swagger | Defined inputs, response models and predictable failure codes support multiple consumers. |
| Presentation | The browser report and Power BI project | A reviewer can inspect a saved example without installing Desktop. |
| Reliability | SQL transaction, failure test, Compose health checks | A working database and a successfully published snapshot are separate events. |

**For a Data Analyst interviewer**, start with two business insights. Health and beauty led revenue, while bed, bath and table led delivered volume. Explain how choosing revenue versus units changes the decision. Follow with the known delivery denominator, the August coverage warning and the caveat that low sales can reflect an unavailable product. Show one visual, the underlying query and a recommendation for what to investigate.

**For a Data Engineer interviewer**, draw the source contracts, SQL layer boundaries and two demand streams. Explain composite keys, typed COPY, foreign keys, transaction rollback, the advisory lock and a reproducible run. Show how a duplicated item and a split payment behave differently. Discuss the cost of a full refresh, CSV publication after commit and the separate server-level verification still needed.

**What to call your responsibility.** Choose verbs that describe your own contribution. Examples include defining a KPI, testing the forecast cutoff, validating a source relationship, adapting the dashboard, or investigating a failed join. If you have only read this guide, run the exercise first. A good independent extension is to add a state-level lateness report, validate its denominators and commit your tests as a new change.

### What would make this operational?

1. Obtain time-stamped stock movements, on-order quantities, stockouts, cancellations as known at each origin and supplier-specific receipts. Reconstruct availability before estimating lost sales.
2. Model sparsity and changing product lifecycles. Evaluate weekly or lead-time totals, add prediction intervals and compare ordering cost, fill rate and holding cost in a multi-period backtest.
3. Isolate read-only credentials, authenticate remote access, add audit history and backups, and support incremental loads with late updates. Measure performance on a real PostgreSQL server before promising a service level.
4. Review the report with a buyer, build and reconcile the native Power BI report, and record which decisions a human can approve.

**Interview checkpoint.** If asked about the biggest challenge, use the test-window reversal. Explain why keeping the validation choice preserves a fair evaluation. It shows you can report a disappointing result and turn it into a better experiment.

## Chapter 16. Revision and troubleshooting

### A practical revision plan

| Session | Output to produce without copying |
| --- | --- |
| 1. Source and Python | Draw the key relationships and write a check for duplicate item keys. |
| 2. SQL and KPIs | Rebuild revenue twice, once from lines and once from baskets. Demonstrate why joining raw payments inflates it. |
| 3. Forecasting | Draw all three forecast origins, calculate three error metrics by hand, then reproduce the six metric rows. |
| 4. Inventory and serving | Recalculate the Chapter 13 recommendation, change the lead time and query the API for the same SKU. |
| 5. Presentation | Run tests, open the dashboard, rehearse both scripts, and answer five questions per group without looking. |

### Formulas worth remembering

- Revenue = delivered merchandise prices summed once per line. AOV = revenue ÷ distinct delivered orders.
- Late rate = late receipts ÷ receipts with known outcomes. Convert to percent once.
- MAE = mean of absolute differences. RMSE = square root of the mean of squared differences. WAPE = total absolute difference ÷ total absolute actuals. Zero actual volume gives an undefined WAPE.
- ADD = delivered units ÷ observed calendar days. SS = Z × sample standard deviation × √lead days. ROP = ADD × lead days + SS.
- Position = on hand + on order − backorders. Days left = on hand ÷ ADD when ADD is positive.
- Target = SS + max(ADD, forecast total ÷ horizon) × (lead days + 7). Round target minus position up on a valid trigger. Withhold recommendations when inputs are insufficient.

### Three SQL checks to memorize

```sql
SELECT * FROM gold.v_overview;

SELECT model, observations, mae, rmse, wape
FROM gold.forecast_metrics
WHERE split='test' ORDER BY mae;

SELECT stock_status, count(*) AS products, sum(reorder_quantity) AS suggested
FROM gold.fact_replenishment
WHERE is_simulated GROUP BY stock_status ORDER BY stock_status;
```

Read one row from the first query, three from the second on the full run, and five status groups from the third. More than one overview row suggests a grouping change. Missing model scores can mean inadequate training history. A null suggested total can indicate a group where every decision is withheld.

### Functions to locate quickly

| Need | Entry point |
| --- | --- |
| Resolve database settings | `src/config.py → database_url` |
| Inspect a broken source | `src/ingestion.py → paths_for, read_raw, clean, stage` |
| Follow the batch | `src/pipeline.py → main, run, publish` |
| Follow bulk loading | `src/db.py → transfer` and `src/warehouse.py → initialize, build_sales, audit` |
| Find forecast features | `src/forecasting.py → _features, _predict, score, forecast` |
| Check a proposed order | `src/inventory.py → _demand_stats, _forecast_totals, recommend, plan_inventory` |
| Trace a web request | `api/main.py → snapshot, page, stock_rows` and `api/schemas.py` |
| Verify or package a run | `scripts/verify.py → verify` and `dashboard/build_offline.py → capture, build` |

### Commands for a fresh local session

From the repository root, use one database setup from the README. These commands illustrate the optional embedded path for a laptop with Python 3.11 and Node 22 or newer. The first dependency install requires access to the package registries. The Olist files must be present. The environment value applies to this shell session.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm install
export DATABASE_URL="pglite://$PWD/.tmp/local-warehouse"
python -m src.pipeline --inspect
python -m src.pipeline
python -m scripts.verify
python -m scripts.sensitivity
python -m dashboard.build_offline preview/SupplyChainIQ.html
node dashboard/test_web.mjs preview/SupplyChainIQ.html
TEST_DATABASE_URL=pglite://test python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Stop Uvicorn with Ctrl+C before using the same embedded directory in another process. Use a single worker without autoreload for the embedded path. For a standard PostgreSQL server, skip npm and the embedded export, set a private DSN or the local settings from `scripts/configure.py`, then run the Python commands. The Node dashboard test is optional. For containers revisit Chapter 12.

### Troubleshoot by symptom

| Symptom | Likely reason | First safe action |
| --- | --- | --- |
| Missing file list | Archive still zipped or nested | Put the nine CSVs directly inside `data/raw`. Keep original spellings. |
| Header or parsing failure | Reordered columns, spreadsheet edits or wrong delimiter | Compare the first line with `src/contract.py`. Re-extract the original CSV instead of manually guessing values. |
| Duplicate key or orphan | Partial export, mixed versions or inconsistent edits | Isolate the offending IDs and reload one consistent source version. |
| Unmarked directory or protected Olist snapshot | Wrong destination for the chosen mode | Use a separate data directory and disposable database. Do not remove the protection marker. |
| Connection refused or socket denied | Service stopped, wrong port or environment restrictions | Check `docker compose ps -a` and configuration. Use the embedded path if server sockets are unavailable. |
| Password authentication failed | Wrong settings or an existing volume initialized under different credentials | Restore the correct private connection settings. Do not delete the volume to reset a password. |
| `503` | No warehouse, wrong URL or incomplete load | Read the last batch log, verify the DSN and query `gold.run_info`. |
| `404` on forecast | Demo SKU on Olist or an incomplete ID | Search `/products?q=` and use the exact ID returned. |
| `422` | Invalid filters, dates, range or pagination | Try `limit=25&offset=0` and check the schema in Swagger. |
| Empty forecast comparison | Product outside the training cohort or too little history | Check the product's first purchase and compare against an eligible product. |
| WAPE above 100% | Total error larger than observed units | Compare forecast and actual volumes, inspect sparse dates and try earlier cutoffs. |
| Power BI totals inflated | Fact-to-fact relationship or an unfiltered model split | Return to the single-direction model and selected rows. Check a single SKU against SQL. |
| Wrong inventory total | A status filter, pending orders or unknown position | Compare the selected product and date, filter out unknown decisions and read both on-hand and position. |
| Same model, different outputs | Different cutoff, data or package versions | Compare the manifest, `run_info`, package versions, ordering and seed. |
| Tests skipped | No disposable test database selected | Set `TEST_DATABASE_URL` to an isolated test DSN or `pglite://test` after installing the optional engine. |
| Report looks out of date | CSVs and SQL are from different publications | Match the loading timestamps. Rerun the pipeline after fixing disk access, then refresh Power BI. |

### Completion checklist for your own machine

- [ ] Verify raw source attribution and file identities, then run inspection.
- [ ] Confirm the active source label, cutoff, nine file profiles and all six warehouse checks.
- [ ] Reconcile order, line and monthly totals. Explain the exclusion of freight.
- [ ] Compare the three forecast candidates and explain the selection rule.
- [ ] Trace one simulated SKU, supplier and suggested quantity by hand.
- [ ] Exercise the nine routes and one deliberate error response.
- [ ] Run the complete tests, read warnings and verify the actual dashboard in the target browser.
- [ ] Validate Compose startup with a real daemon and reconcile the native Power BI report on Windows.
- [ ] Review `git status` for data or credentials before publishing a repository.
- [ ] Rehearse a concise demonstration and describe the validation limits honestly.

### Glossary

| Term | Plain meaning |
| --- | --- |
| SKU | A stock keeping unit. Here the product ID is the planning key. |
| Grain | The event or entity one row represents. |
| Schema | A named group of tables and views in PostgreSQL. |
| ETL | Extract data, transform it and load it into the target. |
| Manifest | A record of which source files and versions entered a batch. |
| Null | Missing or inapplicable information. Zero is a known value. |
| Fact and dimension | A measured event and an entity that gives the event context. |
| CTE | A named query within a larger SQL statement. |
| Window | Related rows used in a calculation that retains each input row. |
| Transaction | A group of database changes that succeed or roll back together. |
| Idempotency | Repeating the operation leaves the same intended business state. |
| DSN | Connection settings that identify a database and how to reach it. |
| Cohort | Products selected by a shared rule for a fair comparison. |
| Origin and horizon | When the forecast is made and how far ahead it predicts. |
| Lag and leakage | An earlier observed value and the accidental use of future information, respectively. |
| Baseline | A simple comparison method that a more complex approach must justify improving upon. |
| Backtest | Simulating a past forecast and evaluating it against outcomes that were hidden at the time. |
| Intermittent demand | A series with many zero periods and occasional purchases. |
| Lead time | Days between placing an order and receiving it. |
| Safety stock and reorder point | A buffer for variability and the position that triggers replenishment. |
| Slicer and DAX | A Power BI filter and the language used to define measures. |
| Fixture | Reusable test setup such as a directory or a populated temporary database. |
| Container and volume | A packaged running environment and separately persisted storage. |

**Final rehearsal.** Close the guide. Explain why 255 units correspond to 254 orders, why the forecast is 3.5, why the suggested order is eight, and which of these numbers depend on invented supply inputs. Then use Chapter 13 to check every answer.
