# Implementation log

22 December 2026 · SupplyChainIQ · Build and verification

The workspace began empty. This log groups changes by the requested phases. The check marks describe the scope that was executed. Unchecked items are environment-specific checks still open. Full run numbers are in the [implementation report](IMPLEMENTATION_REPORT.md).

| Phase | Files created or revised | What was implemented and checked |
| --- | --- | --- |
| 1. Inspect | `data/raw/*.csv`, `data/README.md`, `DATA_NOTICE.md` | Downloaded the official Olist archive. Checked nine ordered headers, 52 column occurrences, key uniqueness, missing values, timestamps and delivered-order coverage. |
| 2. Design | `src/__init__.py`, `src/contract.py`, `.gitignore`, `docs/ARCHITECTURE.md` | Separated source, typed and serving layers. Split retrospective sales from gross demand. Checked the contract against the real files. |
| 3. Configure | `requirements.txt`, `pyproject.toml`, `.env.example`, `src/config.py`, `scripts/configure.py`, `package.json` | Python 3.11 virtual environment built using locally cached wheels. Package checks passed. Optional engine loaded PostgreSQL 19.0. Config generator checked for safe repeated execution. |
| 4. Ingest | `src/ingestion.py`, `src/demo.py` | `paths_for` and `read_raw` reject missing or malformed inputs. `generate_demo` creates repeatable marked fixtures. Tested missing sources, ZIP prefixes, column order and input protection. |
| 5. Transform | `src/pipeline.py`, `src/warehouse.py`, `sql/01_bronze.sql`, `sql/02_silver.sql` | Typed validation and row profiling processed 1,550,922 records, retaining 1,289,091 Silver rows. Missing parent, conflicting ID and invalid numeric tests passed. |
| 6. Load | `sql/00_database.sql`, `sql/03_gold.sql`, `src/db.py`, `src/embedded.py`, `scripts/embedded.mjs` | Transactional schema creation and COPY ran in PGlite. Two full runs agreed. The separate CI service exercises native network transport. |
| 7. Analytics | `sql/04_transform.sql`, `sql/05_views.sql`, `sql/06_analysis.sql` | Built 17 tables and nine Gold views. All nine analytical statements ran. Source, line, order and calendar totals reconciled. |
| 8. Forecast | `src/forecasting.py`, `scripts/sensitivity.py` | Fixed origins, 50 training-selected SKUs and three candidates. Checked that modifying test outcomes does not change validation or test predictions. Repeated the protocol at three earlier cutoffs. |
| 9. Inventory | `src/inventory.py` | Reproducible vendor receipts, balances and decisions. Tested threshold edges, sparse dates, missing lead times, Z and formula reconciliation. |
| 10. API | `api/__init__.py`, `api/main.py`, `api/schemas.py` | Nine GET routes and Swagger. Verified real responses with TestClient and synthetic error cases. |
| 11. Reporting | `dashboard/__init__.py`, `dashboard/web/{index.html,style.css,app.js,mark.svg}`, `dashboard/build_offline.py`, `dashboard/test_web.mjs`, `dashboard/{Gold.pq,measures.dax,theme.json,POWER_BI.md}` | Built a five-section interactive browser app, 94-response offline sample and editable Power BI report and semantic model in `dashboard/powerbi/`. Static model and four JavaScript behavior checks passed. |
| 12. Quality and packaging | `tests/{conftest,test_demo,test_ingestion,test_warehouse,test_forecasting,test_inventory,test_api}.py`, `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.github/workflows/ci.yml` | 74 local Pytest tests passed. Ruff passed. Both Compose configurations validated. See [CI runs](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml) for native service and browser evidence. |
| 13. End-to-end verification | `scripts/verify.py`, `docs/evidence/{verification.json,report.json,sensitivity.csv,guide_queries.json}` | Queried all business endpoints, root, docs and OpenAPI. SQL and API totals agreed. Verified rollback on a deliberately failed batch. |
| 14. Documentation | `README.md`, `docs/{ARCHITECTURE,DATA_DICTIONARY,IMPLEMENTATION_REPORT,IMPLEMENTATION_LOG}.md`, `docs/revenue.svg` | Mapped 247 database fields including views. Recorded the source, operating procedures, results and remaining checks. |
| 15. Learning | `docs/{STUDY_GUIDE,INTERVIEW_QUESTIONS}.md`, private `preview/` | Built 16 chapters, 115 Q&As and two presentation scripts. Executed 34 guide SQL statements, including all 15 SQL interview answers, and one dictionary query. Traced the Olist SKU in Chapter 13 through three HTTP calls. |

## Commands and outcomes

These are the relevant commands for reproducing the verification. Paths for scratch outputs are generalized to the project root. The optional PGlite package was obtained from the npm registry. The normal install is `npm install`. The local virtual environment used cached distributions because the shell could not reach public registries.

```bash
python -m pip check
export DATABASE_URL="pglite://$PWD/.tmp/local-warehouse"
python -m src.pipeline
python -m src.pipeline
python -m scripts.sensitivity
python -m scripts.verify
python -m dashboard.build_offline preview/SupplyChainIQ.html
node dashboard/test_web.mjs preview/SupplyChainIQ.html
TEST_DATABASE_URL=pglite://test python -m pytest -q
python -m ruff check .
python -m ruff format --check .
docker compose config --quiet
DATA_MODE=demo docker compose config --quiet
```

The two Compose checks used temporary environment settings. Generate private settings with `python scripts/configure.py` before running locally. No secrets or machine-specific application settings belong in the repository.

## Issues found and resolved

- Anonymous website download asked for sign-in. Kaggle's own published cURL endpoint supplied the archive. The initial text and column inspection preceded the ETL rules.
- Docker could not connect to its socket. PostgreSQL 16 initialization could not allocate shared memory. Local TCP binding was restricted. A separate embedded PostgreSQL engine executed the SQL and TestClient served requests in process.
- Direct COPY on a view failed during the first synthetic batch. Export now uses `COPY (SELECT * FROM …) TO STDOUT`. The failed transaction did not publish data.
- Five API tests initially failed because PostgreSQL text timestamps ended with `+00`. A response validator now handles text and native datetimes. The expanded final suite passed with one Starlette transport deprecation warning.
- The initial exploratory demand series used delivered items. It was replaced for modeling with gross purchase attempts to avoid looking ahead at final fulfillment. ADD and historical sales remain delivered-only. The report contains the final experiment only.
- The monthly series has a missing November 2016. The display marks the calendar gap. SQL month-over-month growth requires adjacent months.
- Local HTML tests used captured data and a JavaScript DOM substitute. The Docker job captures ten Chrome screenshots. Power BI Desktop refresh remains a separate check.

## Checklist

- [x] Actual ingestion, profiling, three layers, SQL and repeatable embedded warehouse.
- [x] Leakage checks, held-out metrics, earlier cutoffs, inventory math and provenance.
- [x] FastAPI routes, offline HTML, Power BI assets, docs, guide and exercises.
- [x] Local automated checks, formatting and both Compose configurations.
- [x] Configure [GitHub Actions](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ/actions/workflows/ci.yml) for PostgreSQL, Chrome, Docker Compose and report validation.
- [x] Add automated browser checks at 390 px and 1440 px for all five pages.
- [x] Assemble the five-page PBIP, validate references and compare all model columns to the Gold tables.
- [ ] Refresh in Power BI Desktop and visually compare the rendered cards against `gold.v_overview`.
- [x] Review [repository ownership](https://github.com/Shreenidhibalasubramanian/SupplyChainIQ), public visibility and exclusions for source publication.
