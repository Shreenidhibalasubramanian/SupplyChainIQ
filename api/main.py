"""SupplyChainIQ REST endpoints. Start with `uvicorn api.main:app` from the project root."""

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi import Path as PathParam
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg import sql
from psycopg.rows import dict_row

from api import schemas as s
from src.config import database_url
from src.db import connect

LOGGER = logging.getLogger(__name__)
WEB = Path(__file__).resolve().parents[1] / "dashboard" / "web"
app = FastAPI(
    title="SupplyChainIQ",
    version="1.0.0",
    description=(
        "Delivered merchandise sales in BRL. Forecasts use gross purchase attempts, including later cancellations. Each response identifies Olist or demo data. "
        "Supplier and inventory records are always simulated. "
        "WAPE is a ratio. Late delivery percentages use 0 to 100."
    ),
    responses={503: {"description": "Database unavailable or pipeline has not completed"}},
)
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
Row = dict[str, Any]


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    """Serve the dashboard from the same origin as its data."""
    return FileResponse(WEB / "index.html")


@dataclass(frozen=True)
class Snapshot:
    connection: psycopg.Connection[Row]
    meta: s.Metadata


def snapshot() -> Iterator[Snapshot]:
    """Use one consistent, read-only view of the warehouse per request."""
    try:
        try:
            dsn = database_url()
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(503, "Configure DATABASE_URL before starting the API.") from exc
        with connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '20s'")
            row = conn.execute("SELECT * FROM gold.run_info LIMIT 1").fetchone()
            if row is None:
                raise HTTPException(503, "No published run. Load the warehouse first.")
            yield Snapshot(conn, s.Metadata.model_validate(row))
    except (psycopg.errors.UndefinedTable, psycopg.errors.InvalidSchemaName) as exc:
        LOGGER.warning("Warehouse object missing (%s)", exc.sqlstate)
        raise HTTPException(503, "Warehouse unavailable. Run the pipeline first.") from exc
    except (psycopg.OperationalError, psycopg.ProgrammingError) as exc:
        # Never expose credentials, SQL text or internal database diagnostics over HTTP.
        LOGGER.warning("Database request failed (%s)", type(exc).__name__)
        raise HTTPException(
            503, "Database unavailable. Check PostgreSQL and DATABASE_URL."
        ) from exc


Database = Annotated[Snapshot, Depends(snapshot)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=10_000_000)]
Search = Annotated[str, Query(max_length=100, description="Partial product ID or category")]
Category = Annotated[str | None, Query(min_length=1, max_length=160)]


def page(
    db: Snapshot,
    query: sql.Composable,
    order: sql.SQL,
    limit: int,
    offset: int,
    params: Row | None = None,
    total: int | None = None,
) -> Row:
    """Count matches before pagination, including requests past the last page."""
    values = {**(params or {}), "limit": limit, "offset": offset}
    count = sql.SQL("SELECT COUNT(*) AS n FROM ({}) AS matches").format(query)
    data = sql.SQL("{} ORDER BY {} LIMIT %(limit)s OFFSET %(offset)s").format(query, order)
    if total is None:
        total = db.connection.execute(count, values).fetchone()["n"]
    items = db.connection.execute(data, values).fetchall()
    return {
        "meta": db.meta,
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }


@app.get("/health", tags=["System"])
def health(db: Database) -> s.Health:
    """Ready when PostgreSQL and the pipeline's run metadata are available."""
    return s.Health(meta=db.meta)


PRODUCT_FILTER = sql.SQL("""
    WHERE (%(category)s::text IS NULL OR category_name = %(category)s)
      AND (strpos(lower(product_id), lower(%(q)s)) > 0
        OR strpos(lower(category_name), lower(%(q)s)) > 0)
""")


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


@app.get("/analytics/overview", tags=["Analytics"])
def overview(db: Database) -> s.Overview:
    """All-period KPIs, categories, customer states and the ten highest-revenue sellers."""
    execute = db.connection.execute
    kpis = execute("SELECT * FROM gold.v_overview").fetchone()
    categories = execute(
        "SELECT * FROM gold.v_category_performance ORDER BY revenue DESC, category_name"
    ).fetchall()
    regions = execute("SELECT * FROM gold.v_region ORDER BY revenue DESC, state").fetchall()
    sellers = execute(
        "SELECT * FROM gold.v_seller_performance ORDER BY revenue DESC, seller_id LIMIT 10"
    ).fetchall()
    return s.Overview(meta=db.meta, **kpis, categories=categories, regions=regions, sellers=sellers)


@app.get("/analytics/product-performance", tags=["Analytics"])
def product_performance(
    db: Database,
    sort: Literal["top", "slow", "revenue"] = "top",
    q: Search = "",
    category: Category = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> s.Page[s.ProductSales]:
    """Rank by units sold (top or slow) or revenue. Ties resolve deterministically."""
    order = {
        "top": sql.SQL("units DESC, revenue DESC, product_id"),
        "slow": sql.SQL("units, revenue, product_id"),
        "revenue": sql.SQL("revenue DESC, units DESC, product_id"),
    }[sort]
    query = sql.SQL("SELECT * FROM gold.v_product_performance ") + PRODUCT_FILTER
    result = page(db, query, order, limit, offset, {"category": category, "q": q})
    return s.Page[s.ProductSales](**result)


@app.get("/analytics/sales-trends", tags=["Analytics"])
def sales_trends(
    db: Database,
    grain: Literal["day", "month"] = "month",
    start: date | None = None,
    end: date | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> s.Page[s.SalesPeriod]:
    """Inclusive purchase dates. A month at either boundary can be partial."""
    if start and end and start > end:
        raise HTTPException(422, "start must be on or before end")
    if grain == "month" and start is None and end is None:
        query = sql.SQL(
            "SELECT month_start AS period, revenue, orders, units FROM gold.v_monthly_sales"
        )
    else:
        query = sql.SQL("""
            SELECT date_trunc(%(grain)s, purchase_date::timestamp)::date AS period,
                   SUM(revenue) AS revenue, SUM(units) AS units, COUNT(*) AS orders
            FROM gold.fact_orders
            WHERE (%(start)s::date IS NULL OR purchase_date >= %(start)s)
              AND (%(end)s::date IS NULL OR purchase_date <= %(end)s)
            GROUP BY 1
        """)
    params = {"grain": grain, "start": start, "end": end}
    result = page(db, query, sql.SQL("period"), limit, offset, params)
    return s.Page[s.SalesPeriod](**result)


@app.get(
    "/forecast/{product_id}",
    tags=["Forecast"],
    responses={404: {"description": "Unknown SKU"}},
)
def forecast(
    db: Database,
    product_id: Annotated[str, PathParam(min_length=1, max_length=128)],
    history_days: Annotated[int, Query(ge=1, le=730)] = 90,
) -> s.ProductForecast:
    """Daily history and predictions for a SKU. Evaluation metrics cover the entire model cohort."""
    execute = db.connection.execute
    product = execute(
        "SELECT * FROM gold.dim_product WHERE product_id = %s", (product_id,)
    ).fetchone()
    if not product:
        raise HTTPException(404, "Unknown product_id. Search /products first.")
    history = execute(
        """
        WITH sales AS (
            SELECT demand_date, units FROM gold.fact_purchase_demand WHERE product_id = %s
        )
        SELECT d.calendar_date AS demand_date, COALESCE(s.units, 0) AS units
        FROM gold.dim_date d LEFT JOIN sales s ON d.calendar_date = s.demand_date
        WHERE d.calendar_date BETWEEN %s::date - (%s::int - 1) AND %s::date
          AND d.calendar_date >= (SELECT MIN(demand_date) FROM sales)
        ORDER BY d.calendar_date
    """,
        (product_id, db.meta.as_of, history_days, db.meta.as_of),
    ).fetchall()
    forecasts = execute(
        """
        SELECT * FROM gold.fact_forecast WHERE product_id = %s ORDER BY forecast_date, model
    """,
        (product_id,),
    ).fetchall()
    metrics = execute(
        "SELECT * FROM gold.forecast_metrics ORDER BY split DESC, mae, model"
    ).fetchall()
    return s.ProductForecast(
        meta=db.meta,
        product=product,
        history=history,
        forecasts=forecasts,
        metrics=metrics,
    )


def stock_rows(
    db: Snapshot,
    status: s.StockStatus | None,
    q: str,
    limit: int,
    offset: int,
    recommendations: bool,
) -> s.StockPage:
    """Return a filtered page with group counts over the entire matching result."""
    query = sql.SQL("""
        SELECT r.*, i.supplier_id, i.on_hand, i.on_order, i.backorders, i.inventory_position,
               p.category_name
        FROM gold.fact_replenishment r
        JOIN gold.fact_inventory_snapshot i USING (product_id, snapshot_date)
        JOIN gold.dim_product p USING (product_id)
        WHERE (%(status)s::text IS NULL OR stock_status = %(status)s)
          AND (strpos(lower(r.product_id), lower(%(q)s)) > 0
            OR strpos(lower(p.category_name), lower(%(q)s)) > 0)
          AND (NOT %(only_positive)s OR reorder_quantity > 0)
    """)
    order = sql.SQL("""
        CASE stock_status WHEN 'critical' THEN 1 WHEN 'reorder_soon' THEN 2
             WHEN 'healthy' THEN 3 WHEN 'excess' THEN 4 ELSE 5 END,
        reorder_quantity DESC NULLS LAST, r.product_id
    """)
    params = {"status": status, "q": q, "only_positive": recommendations}
    aggregate = sql.SQL("""
        SELECT stock_status, COUNT(*) AS n, COALESCE(SUM(reorder_quantity), 0) AS qty
        FROM ({}) AS matches GROUP BY stock_status
    """).format(query)
    groups = db.connection.execute(aggregate, params).fetchall()
    return s.StockPage(
        **page(db, query, order, limit, offset, params, total=sum(g["n"] for g in groups)),
        status_counts={g["stock_status"]: g["n"] for g in groups},
        total_reorder_units=sum(g["qty"] for g in groups),
    )


@app.get("/inventory/status", tags=["Simulated planning"])
def inventory_status(
    db: Database,
    status: s.StockStatus | None = None,
    q: Search = "",
    limit: Limit = 25,
    offset: Offset = 0,
) -> s.StockPage:
    """Simulated inventory coverage, grouped counts and planned units. Highest risk first."""
    return stock_rows(db, status, q, limit, offset, recommendations=False)


@app.get("/inventory/recommendations", tags=["Simulated planning"])
def recommendations(
    db: Database,
    status: s.StockStatus | None = None,
    q: Search = "",
    limit: Limit = 25,
    offset: Offset = 0,
) -> s.StockPage:
    """Simulated replenishments with a positive purchase quantity."""
    return stock_rows(db, status, q, limit, offset, recommendations=True)


@app.get("/suppliers/performance", tags=["Simulated planning"])
def supplier_performance(db: Database, limit: Limit = 25, offset: Offset = 0) -> s.Page[s.Supplier]:
    """Simulated delivery metrics ordered by late percentage, highest first."""
    return s.Page[s.Supplier](
        **page(
            db,
            sql.SQL("SELECT * FROM gold.v_supplier_performance"),
            sql.SQL("late_pct DESC NULLS LAST, supplier_id"),
            limit,
            offset,
        )
    )
