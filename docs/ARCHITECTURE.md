# Architecture and data flow

SupplyChainIQ rebuilds one historical snapshot at a time. Batch work runs in Python and PostgreSQL. Read clients never compute an order recommendation or train a model during a request.

```mermaid
flowchart TD
    O["Olist CSVs"] --> P["Validate and stage"]
    D["Synthetic fixtures"] --> P
    P --> B["Bronze originals"]
    P --> S["Silver typed rows"]
    B --> V["Reconcile counts"]
    S --> V
    V --> G["Gold dimensions and sales"]
    G --> R["Gross requests"]
    R --> F["Forecast and evaluate"]
    G --> H["Delivered history"]
    H --> I["Inventory rules"]
    F --> I
    X["Simulated balances and suppliers"] --> I
    G --> A["Audit and commit"]
    F --> A
    I --> A
    A --> Q["Read-only API"]
    Q --> W["Live web dashboard"]
    Q --> T["Offline HTML sample"]
    A --> E["Gold tables and files"]
    E --> M["Power BI import"]
```

The two input options are mutually exclusive. In the Olist path the original files remain unchanged. The demo path generates its own nine CSVs with a marker under `data/simulated/demo`. Both paths use the same schema and transformations.

## Boundaries and responsibilities

| Boundary | Code | Responsibility |
| --- | --- | --- |
| Contract | `src/contract.py`, `src/config.py`, `src/demo.py` | Nine ordered headers, file names, configuration and reproducible test input |
| Input quality | `src/ingestion.py` | Missing files, required values, lengths and numeric ranges, key uniqueness, orphan checks and file fingerprints |
| Storage | `src/db.py`, `src/warehouse.py`, `sql/01–03` | Transaction, bulk loading, DDL, controlled refresh and audit |
| Analytics | `sql/04_transform.sql`, `sql/05_views.sql`, `sql/06_analysis.sql` | Delivered baskets, ranked sellers, categories, regions, daily and monthly series, payments, ratings and growth |
| Evaluation | `src/forecasting.py`, `scripts/sensitivity.py` | Fixed-origin training and validation, locked selection, test and earlier cutoffs |
| Decisions | `src/inventory.py` | Synthetic assumptions, rates on the delivered calendar and order-up-to calculations |
| Orchestration | `src/pipeline.py` | Stage a consistent run, run analytics and models, check results, commit and publish files |
| Serving | `api/main.py`, `api/schemas.py` | FastAPI contracts, read-only snapshot, bound filters, pagination and errors |
| Reporting | `dashboard/web`, `dashboard/build_offline.py`, `dashboard/POWER_BI.md` | Browser queries, saved sample and native BI assembly from Gold |
| Operations | `scripts/configure.py`, `scripts/verify.py`, Compose and CI | Private settings, database health, HTTP checks and reproducible tests |

## Model relationships

```mermaid
flowchart TD
    C["Customer"] --> O["Delivered orders"]
    C --> L["Order lines"]
    O --> L
    S["Seller"] --> L
    T["Category"] --> P["Product"]
    P --> L
    P --> D["Daily and monthly sales"]
    P --> Q["Gross demand"]
    P --> F["Forecast"]
    P --> I["Inventory balance"]
    U["Simulated supplier"] --> I
    U --> H["Simulated receipts"]
    I --> R["Replenishment"]
```

Arrows summarize database parent-to-child keys. The calendar links the dated facts. The BI model uses single-direction dimension filters, without direct fact-to-fact relationships. Refer to the [data dictionary](DATA_DICTIONARY.md) and [Power BI model](../dashboard/POWER_BI.md) for role-specific dates and filter directions.

## Publication contract

1. The validated source remains at its original path. Silver is staged under `data/.sciq-*`. Raw records are loaded into text columns and typed records into Silver. File counts are compared with SQL counts at both layers.
2. On the first load, only an empty set of application schemas is accepted. A transaction-scoped advisory lock serializes loaders targeting this database. Later runs require the matching schema marker. The loader truncates only the enumerated project tables and does not cascade. It refuses to refresh real results in demo mode.
3. SQL creates the calendar and reporting facts. Data flows from the newly inserted Gold facts to temporary CSVs and then to modeling. A failed model or audit rolls back the database. Other sessions can be blocked during the refresh.
4. Database commit precedes local directory publication. Output markers reduce accidental overwrites. Do not mix other files into generated directories. Concurrent publishers to a shared folder are unsupported. Compare `run_info.loaded_at` to `report.json` after interrupted exports. Recreate any failed exports by rerunning the whole job.
5. The regular server path uses psycopg 3 with PostgreSQL 16 configured in Compose. The optional `pglite://` path starts a local subprocess via `src/embedded.py` and `scripts/embedded.mjs`. It uses PostgreSQL compiled to WebAssembly, parameter binding and CSV blobs. It serializes requests and requires a single process per directory. It supports the project query subset only. It cannot verify authentication, client/server networking, multiple writers or Docker startup.

## Why this design

Pandas is practical for profiling these inputs one file at a time. SQL gives stakeholders one definition of each sales total. A 50-product comparison focuses model work on products with sufficient dated history. A vectorized mean covers the remaining observed products. The inventory engine computes sparse-calendar moments without building millions of empty rows. No message broker or scheduling service is required for a historical, on-demand rebuild.

The program holds one file and working copies in memory and loads a full snapshot on each run. A larger system would need partitioned or incremental loading, warehouse migrations, separate reader privileges, access controls, watermarks for delayed changes, immutable runs and metrics on processing time and drift. The local API binds to loopback in the documented host setup. Add authentication and a separate read-only database role before opening network access.
