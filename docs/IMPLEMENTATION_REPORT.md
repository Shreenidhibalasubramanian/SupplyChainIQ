# SupplyChainIQ implementation report

**Verified on 22 December 2026** using the original Olist download, an embedded PostgreSQL 19.0 engine (PGlite 0.6.3) and FastAPI's in-process test client. The historical analysis cutoff is **29 August 2018**. Inventory and vendor outputs are simulations. The software is a portfolio demonstration and has no ability to place purchase orders.

## 1. Scope and evidence

The project processes all nine source files, validates the joins, builds three layers, reconciles sales, backtests three demand methods, simulates replenishment, serves nine read endpoints and prepares five reporting pages. Two full runs produced identical business totals, Gold counts, inventory distributions and model scores. The refresh added diagnostic counters and a new load timestamp. [Run profile](evidence/report.json) · [SQL and HTTP verification](evidence/verification.json) · [Earlier backtests](evidence/sensitivity.csv) · [Study query checks](evidence/guide_queries.json).

## 2. Source and processing counts

| Source | Raw and Bronze | Silver | Removed |
| --- | ---: | ---: | ---: |
| Customers | 99,441 | 99,441 | 0 |
| Geolocation | 1,000,163 | 738,332 | 261,831 |
| Order items | 112,650 | 112,650 | 0 |
| Payments | 103,886 | 103,886 | 0 |
| Reviews | 99,224 | 99,224 | 0 |
| Orders | 99,441 | 99,441 | 0 |
| Products | 32,951 | 32,951 | 0 |
| Sellers | 3,095 | 3,095 | 0 |
| Category translations | 71 | 71 | 0 |
| **Total records** | **1,550,922** | **1,289,091** | **261,831** |

Gold has 17 tables containing 1,122,537 rows at several different grains, plus nine analytical views. This sum includes repeated representations of transactions, dimensions, metadata, model outputs and simulations. It is not a count of sales. All 26 relations are exported as CSVs.

| Selected fact | Rows | Meaning |
| --- | ---: | --- |
| Delivered orders | 96,478 | One checkout per row |
| Delivered order items | 110,197 | Units on those orders |
| Delivered daily demand | 92,587 | Nonempty product-days |
| Gross daily purchase demand | 94,590 | Product-days with 112,649 requested units through cutoff |
| Delivered monthly demand | 60,881 | Product-months with activity |
| Forecast | 465,514 | 4,200 backtest rows plus 461,314 future estimates |
| Inventory snapshots and recommendations | 32,951 each | One simulated balance and decision per product |
| Supplier deliveries | 72 | 12 simulated receipts for each of six fictional suppliers |

## 3. Quality and business interpretation

All nine file and row contracts loaded. All required child keys matched. The program removed exact duplicates only in geolocation. It retained 33 geographic observations outside the rough regional bounding box with a warning count. The geography used for revenue is the customer state. No coordinate join is used to calculate sales.

Of 99,441 order headers, 775 lacked items and none of these was delivered. Eight delivered orders had no receipt timestamp. They remain in sales and are excluded from the delivery denominator. In 23 orders the handoff timestamp was later than the customer receipt. The program records these and avoids carrier-leg calculations. Missing categories for 610 products map to unknown. Thirteen products keep an untranslated Portuguese label.

All six warehouse checks passed. They cover source-to-sales reconciliation, daily units and monthly revenue, gross quantities, forecast coverage, planning formulas and one plan per SKU. Independent SQL checks found zero order-to-item reconciliation failures, zero missing or duplicated future selections, zero safety-stock or reorder-point discrepancies and zero mismatched product-month aggregates.

| Delivered sales KPI | Observed value |
| --- | ---: |
| Merchandise excluding freight | R$13,221,498.11 |
| Average order value | R$137.04 |
| Average elapsed time to receipt | 12.56 days |
| Late deliveries | 6,534 of 96,470 assessed (6.77%) |
| Highest revenue month | November 2017, R$987,765.37 |
| Highest revenue category | Health and beauty, R$1,233,131.72 |
| Highest volume category | Bed, bath and table, 10,953 units |
| São Paulo state share | 38.33% of merchandise revenue |

Category leadership depends on the decision. Staffing is sensitive to units handled. Commercial reviews also need revenue, cost and margin. A zero delivered count on 735 catalogue items cannot distinguish later cancellations, unavailable stock or lack of interest.

## 4. Forecast evaluation

Each candidate was evaluated on 50 training-selected products for 14 days per split. Features include lagged demand, trailing means, weekday and month. The forecast target is **gross checkout units**, including purchases later canceled. The training cutoff was 1 August 2018. Validation ran from 2 through 15 August and test from 16 through 29 August. Each row below pools 700 product-days.

| Method | Validation MAE | Validation RMSE | Validation WAPE | Test MAE | Test RMSE | Test WAPE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 28-day moving average | **0.4250** | 0.7399 | 135.23% | 0.3364 | **0.5424** | 228.64% |
| Weekly seasonal naïve | 0.5057 | 1.0784 | 160.91% | **0.3243** | 0.7774 | **220.39%** |
| Random forest | 0.4267 | **0.7245** | 135.76% | 0.3789 | 0.5660 | 257.50% |

Selection used validation MAE only. The moving average predicted 205.5 units against 103 observed on test. Its pooled absolute error was 235.5 units. Weekly repetition had the smallest test MAE, but using test results to switch winners would bias the evaluation. The other 32,901 products used trailing means and were outside the model-comparison cohort.

**Interpretation.** Daily demand is sparse and recorded activity drops sharply near the end. Prior selected-model test WAPEs at May, June and July month-ends were 203.78%, 161.84% and 163.51%. The low daily MAE does not establish accuracy at SKU level. A constant zero estimate would have a test MAE of 103/700 despite missing every unit. Compare demand occurrence, lead-time totals, service outcomes and economic costs before considering operational use.

## 5. Inventory checks

| Simulated assessment | Products | Suggested units |
| --- | ---: | ---: |
| Critical | 1,813 | 2,990 |
| Reorder soon | 580 | 900 |
| Healthy | 14,075 | 0 |
| Excess | 13,871 | 0 |
| Insufficient evidence | 2,612 | Withheld |
| **Total** | **32,951** | **3,890** |

There are 2,393 positive recommendations. All scenario tables carry `is_simulated=true`. The 90-day history, sample deviation, lead-time arithmetic, Z of 1.65 and seven-day purchasing buffer are documented in Chapters 8 and 13. The simulated eight-unit recommendation for product `2b4609f8948be18874494203496bc318` was checked in SQL and the API. No Olist warehouse balances, procurement records or actual shortages are implied.

## 6. Verification matrix

| Component | Result | Boundary |
| --- | --- | --- |
| SQL warehouse | Passed | Embedded PostgreSQL 19.0. All nine analytical statements and 35 SQL statements in the guide and dictionary executed. |
| FastAPI | Passed | Nine data routes, root, Swagger and OpenAPI returned 200 in TestClient on Olist. Negative cases tested on synthetic inputs. |
| Pytest | 74 passed, 0 failed, 0 skipped | One Starlette deprecation warning about the HTTP test transport. |
| Dashboard | Four JavaScript checks passed | 94 captured API responses. The saved dashboard tests exercise all five routes, SVGs, selectors and navigation. Chrome checks run in CI. |
| Power BI | Editable PBIP and semantic model | Five pages, 59 visuals and controls, 17 tables, 22 relationships and 37 measures. Offline tests check fields, layout, joins and source types. Desktop refresh and visual rendering require Windows. |
| Ruff | Passed | Lint and format checks. |
| Docker Compose | Both configurations validated locally | CI builds the images and checks service health, pipeline completion, HTTP responses and browser layouts with synthetic data. |
| Native PostgreSQL 16 | Dedicated CI service | The isolated test job checks the server version and reconciles SQL with FastAPI. The full Olist run used the separate embedded engine. |
| Git and GitHub | [Public repository](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ) | [Current verification results](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml) for the exact revision. Original CSVs, full exports, secrets and Power BI caches are excluded. |

## 7. Files and remaining work

Use the [README](../README.md) to start the application, the [architecture](ARCHITECTURE.md) for design boundaries, the [dictionary](DATA_DICTIONARY.md) for all field definitions, the [guide](STUDY_GUIDE.md) for 16 chapters, the [interview bank](INTERVIEW_QUESTIONS.md) for 115 Q&As and the [implementation log](IMPLEMENTATION_LOG.md) for commands, fixes and status. [Power BI instructions](../dashboard/POWER_BI.md) cover the model, DAX and layout.

For a presentation in Power BI Desktop, refresh the supplied PBIP with the matching Gold folder, check each page against the references and save a local PBIX if needed. The public website is a saved dashboard. It does not host a database or execute purchase orders.

Historical data and extracts adapted from [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
