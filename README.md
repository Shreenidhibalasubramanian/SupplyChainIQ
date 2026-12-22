# SupplyChainIQ

[![Verification](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml/badge.svg)](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml)

**Supply chain analytics and inventory planning with Olist**

[Explore the interactive dashboard](https://shreenidhibalasubramanian.github.io/SupplyChainIQ/) · [Open the Power BI project](dashboard/powerbi) · [See the checks](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml)

Python 3.11 · Pandas · NumPy · PostgreSQL · scikit-learn · FastAPI · Pydantic · Power BI · Pytest · Ruff · Docker Compose

How many units should a buyer replenish when sales are intermittent and the available data has no stock ledger? SupplyChainIQ follows the decision from nine marketplace exports to a reproducible forecast comparison and an explicitly simulated purchase recommendation.

[Implementation report](docs/IMPLEMENTATION_REPORT.md) · [Study guide](docs/STUDY_GUIDE.md) · [115 interview questions](docs/INTERVIEW_QUESTIONS.md) · [Data dictionary](docs/DATA_DICTIONARY.md) · [Power BI](dashboard/POWER_BI.md)

## Results from the historical run

| Delivered merchandise | Checkouts | Units | Average basket | Late receipts |
| ---: | ---: | ---: | ---: | ---: |
| R$13,221,498.11 | 96,478 | 110,197 | R$137.04 | 6.77% |

**The finding that changed the recommendation.** The 28-day average narrowly beat a random forest on validation MAE. On the final 700 product-days it forecast 205.5 units against 103 observed, with 228.64% WAPE. Daily SKU demand is sparse. These forecasts merit review before buying. The project includes three earlier backtests to show how the conclusion depends on the cutoff.

Inventory balance, open orders, backorders, lead times and supplier receipts are simulated. The scenario recommends 3,890 units across 2,393 products and withholds decisions for 2,612 products. No real Olist stockouts or cost savings were measured.

## Explore the dashboard

![Delivered merchandise by month from verified Gold exports](docs/revenue.svg)

[Try the five-page dashboard](https://shreenidhibalasubramanian.github.io/SupplyChainIQ/) or save [docs/index.html](docs/index.html) and open it offline. It includes the historical summaries, the first 12 rows of each saved ranking or stock filter and forecasts for the displayed products. The running API supports the full catalog.

**A two-minute tour**

1. On **Overview**, switch between sales and order count. Check whether a high-revenue month also had more baskets.
2. On **Forecast**, compare validation and test errors. Explain why the lowest validation error still leaves a buyer exposed to excess stock.
3. On **Inventory**, open `2b4609f8…c318`. [Chapter 13](docs/STUDY_GUIDE.md) traces its eight-unit simulated purchase suggestion from demand to reorder point.

## What runs

```mermaid
flowchart TD
    A["Nine Olist exports"] --> B["Pandas validation"]
    B --> C["Bronze originals and Silver typed rows"]
    C --> D["PostgreSQL Gold"]
    D --> E["Gross demand"]
    D --> F["Delivered sales"]
    E --> G["Forecast comparison"]
    G --> I["Replenishment rules"]
    F --> I
    H["Simulated inventory and suppliers"] --> I
    I --> J["Audited publication"]
    D --> J
    J --> K["FastAPI and web dashboard"]
    J --> L["Power BI import"]
```

The batch stages typed data, loads Bronze and Silver, builds Gold, fits and scores models, produces inventory decisions, audits the results and exports the snapshot. All database work runs in one transaction. See [architecture](docs/ARCHITECTURE.md) for locking, recovery and performance boundaries.

## Data and setup

The [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) is published under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The full private project archive contains the original nine files in `data/raw` and the checked Gold exports under `data/processed/gold`. Source-only Git checkouts exclude working datasets. For those, download the dataset ZIP and extract the nine CSVs directly under `data/raw`. Keep original spelling and column order. Alternatively, in a clean checkout use the route below to generate your own **synthetic demo** for tests.

The CSVs supply historical transactions and delivery milestones. Forecast demand counts recorded checkout lines through 29 August 2018 across all statuses. Sales are limited to orders ultimately marked delivered and exclude freight. The forecasting cohort uses only training history. Actual stock, lost demand and procurement lead times are unavailable. Supplier and stock tables always carry `is_simulated=true`. [Data attribution](DATA_NOTICE.md) explains the transformations and scope.

## Quick start with Docker

For a fresh Git checkout, the synthetic example runs without a dataset download.

```bash
python3 scripts/configure.py
mkdir -p data/raw
DATA_MODE=demo docker compose up --build -d
docker compose ps -a
```

Open the [local dashboard](http://127.0.0.1:8000/) once the API is healthy. Use a separate working directory for a demo if you already have the Olist exports.

### Reproduce the historical run

Run commands in the repository root. Start Docker first. Use an empty, dedicated database and keep settings local. The setup script generates a random password only when `.env` is absent. If using a Windows shell, set environment variables with `$env:DATA_MODE = "demo"` in PowerShell instead of the POSIX prefix.

```bash
python3 scripts/configure.py
docker compose config --quiet
docker compose up --build -d
docker compose ps -a
docker compose logs --tail 30 pipeline
curl -fsS http://127.0.0.1:8000/health
```

Open the [dashboard](http://127.0.0.1:8000/) and [Swagger UI](http://127.0.0.1:8000/docs) when the pipeline exits successfully. A stopped batch container with exit code zero is expected. Compose binds the API and database to the local machine. This project has no public authentication layer.

- **Demo only** in a clean checkout with no Olist results, use `DATA_MODE=demo docker compose up --build -d`. Never mix real inputs with generated ones. The pipeline blocks replacing an Olist warehouse or marked export directory with demo data.
- **Refresh** with `docker compose run --rm pipeline` after source changes. The default horizon is 14 days. Adjust `SERVICE_Z` or `FORECAST_HORIZON` in `.env` to explore a different policy. A refresh replaces the active generated snapshot. Save your own files elsewhere.
- **Stop** with `docker compose down`. The named database volume and exported data remain.

The [continuous integration runs](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml) test Compose with synthetic inputs on a clean runner. The [full historical run](docs/evidence/verification.json) used embedded PostgreSQL and the original nine files.

## Native Python and PostgreSQL

Use Python 3.11 and a fresh environment. In Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The project uses no external keys.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.pipeline --inspect
```

Choose **one** database approach.

1. For a database-only container, run `python scripts/configure.py` then `docker compose up -d db`. The Python process reads the local mapped port, default 5434.
2. For an existing server, create a dedicated database as an authorized owner using `psql -d postgres -f sql/00_database.sql`. Set `DATABASE_URL` privately to a psycopg DSN for that database. The user must be able to create and refresh schemas. Do not put credentials into Git. `.env.example` lists all settings.
3. For local single-process verification without a server, install Node 22 or newer and run `npm install`. Set `export DATABASE_URL="pglite://$PWD/.tmp/local-warehouse"` in a POSIX shell. For PowerShell, use `$env:DATABASE_URL = "pglite://.tmp/local-warehouse"`. Stop any running app before opening that same embedded directory in another process. Use a single Uvicorn worker.

Then run the application.

```bash
python -m src.pipeline
python -m scripts.verify
python -m scripts.sensitivity
python -m dashboard.build_offline preview/SupplyChainIQ.html
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

The first command performs ETL, SQL aggregation, chronological model comparison, future prediction and inventory planning together. It requires the real files and reports missing paths. `--inspect` profiles sources without a database. `--demo` explicitly uses synthetic inputs. For a separate, local demo with the optional embedded engine installed, use `DATABASE_URL=pglite://.tmp/demo-db python -m src.pipeline --demo --data-dir .tmp/demo-data`. Use the same demo DSN for follow-up commands. Sensitivity cutoffs are specific to the Olist sample. The generated Silver files, 26 Gold CSVs and `report.json` live under the selected data directory. Stop the API with Ctrl+C.

## SQL and model exploration

Run `sql/06_analysis.sql` in any PostgreSQL client connected to the published server. In Compose, from a POSIX shell use the following command.

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1' < sql/06_analysis.sql
```

```sql
SELECT * FROM gold.v_overview;
SELECT model, split, mae, rmse, wape FROM gold.forecast_metrics ORDER BY split, mae;
SELECT stock_status, count(*) AS products, sum(reorder_quantity) AS suggested
FROM gold.fact_replenishment GROUP BY 1;
```

The default experiment selects up to 50 products by volume using history through 1 August 2018, validates on the following 14 days and tests on 16–29 August. A 28-day mean, weekly seasonal naïve model and pooled random forest share the same origins. The winning validation MAE determines the cohort method. Other observed SKUs use their trailing mean. The inventory rule uses at most 90 calendar days of delivered demand with at least 28 required. It uses a configurable Z value, lead time and an extra seven-day order buffer. See [Chapters 7–8](docs/STUDY_GUIDE.md#chapter-7-demand-forecasting-and-machine-learning).

## HTTP interface

Each JSON response includes source metadata. List routes take `limit` (1–200, default 25) and `offset` (default 0). API sales values are BRL. WAPE is a ratio. Late percentages are in percentage points.

| GET | Use |
| --- | --- |
| `/health` | Published snapshot and connection status |
| `/products?q=health&limit=5` | Product lookup, optional exact category |
| `/analytics/overview` | Sales KPIs, categories, regions and leading sellers |
| `/analytics/product-performance?sort=slow` | Rank by top, slow or revenue |
| `/analytics/sales-trends?grain=day&start=2018-08-01&end=2018-08-07` | Inclusive day or month filters |
| `/forecast/2b4609f8948be18874494203496bc318` | Gross history, holdout and future values, cohort scores |
| `/inventory/status?status=critical` | Simulated balances, thresholds and risk counts |
| `/inventory/recommendations` | Positive simulated purchase quantities |
| `/suppliers/performance` | Simulated delivery and lead-time metrics |

## Power BI and testing

Open [SupplyChainIQ.pbip](dashboard/powerbi/SupplyChainIQ.pbip) from a local copy of the repository in Power BI Desktop on Windows. The five report pages, 59 visuals and controls, 17 tables, 22 relationships and 37 measures are defined in the project. Set `GoldFolder` to the absolute path of `data/processed/gold` and refresh. [Setup and reconciliation](dashboard/POWER_BI.md) includes expected numbers and the steps to save a PBIX. The repository excludes local Power BI caches and raw data.

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
# Full local tests with the optional embedded PostgreSQL package installed
TEST_DATABASE_URL=pglite://test python -m pytest -q
node dashboard/test_web.mjs docs/index.html
```

Without `TEST_DATABASE_URL` database tests skip. For native integration tests supply a disposable DSN whose database name ends with `_test`. These tests replace the contents of the dedicated application tables. The demo generator means the tests never require Kaggle. The [GitHub Actions workflow](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml) runs the PostgreSQL 16 suite, Docker Compose startup, API calls over HTTP, desktop and mobile Chrome checks, saved dashboard tests and Microsoft report schema validation. The [implementation report](docs/IMPLEMENTATION_REPORT.md) separates historical evidence from synthetic pipeline tests. Power BI Desktop refresh and rendering require a Windows check.

## Repository map

| Path | Contents |
| --- | --- |
| `src/` | Data contracts, ETL, PostgreSQL access, forecasting and planning |
| `sql/` | Optional database creation, Bronze, Silver, Gold, views and analytics |
| `api/` | Typed FastAPI application and validation |
| `dashboard/` | Browser dashboard, exporter, web tests and editable Power BI project |
| `tests/` | Data, model, inventory, SQL, rollback and API tests |
| `scripts/` | Local setup, evaluation, verification and optional embedded adapter |
| `docs/` | Study guide, evidence, interview bank, architecture and [implementation log](docs/IMPLEMENTATION_LOG.md) |
| `data/` | Local-only source, processed and simulated assets |
| `preview/` | Portable report and guide in the private ZIP, excluded from Git |

## Limitations and next work

The current design rebuilds a single historical snapshot. Demand is intermittent, the last month is incomplete and final delivered status is retrospective. Before any operational use, integrate actual balances and inbound orders, account for stockouts, add access controls, test lead-time demand and simulate service and holding costs.
