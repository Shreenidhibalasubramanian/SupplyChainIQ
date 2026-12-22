"""Transactional warehouse build with explicit lists of project-owned tables."""

import logging
from pathlib import Path
from typing import Any

from src.config import ROOT
from src.db import transfer
from src.ingestion import ORDER

SALES = "run_info dim_date dim_category dim_product dim_seller dim_customer fact_orders fact_order_items fact_daily_demand fact_purchase_demand fact_monthly_demand".split()
MODELS = "fact_forecast forecast_metrics".split()
SIMULATION = (
    "dim_supplier fact_supplier_delivery fact_inventory_snapshot fact_replenishment".split()
)
VIEWS = "v_overview v_monthly_sales v_category_performance v_product_performance v_seller_performance v_region v_supplier_performance v_growth v_order_context".split()


def script(conn: Any, file: str) -> None:
    sql = (ROOT / "sql" / file).read_text(encoding="utf-8")
    if hasattr(conn, "request"):
        conn.request(command="script", sql=sql)
    else:
        conn.execute(sql)


def initialize(conn: Any, source: str) -> None:
    """Refuse collisions. Refresh only tables from the matching schema version."""
    conn.execute("SELECT pg_advisory_xact_lock(7649921)")
    schemas = conn.execute("""SELECT nspname, obj_description(oid,'pg_namespace') AS marker
           FROM pg_namespace WHERE nspname IN ('bronze','silver','gold')""").fetchall()
    if not schemas:
        for file in ("01_bronze.sql", "02_silver.sql", "03_gold.sql"):
            script(conn, file)
        return
    if len(schemas) != 3 or not any(
        s["nspname"] == "bronze" and s["marker"] == "supplychainiq:1" for s in schemas
    ):
        raise ValueError(
            "This database already contains unrelated schemas. Choose a new, empty database."
        )
    current = conn.execute("SELECT source FROM gold.run_info").fetchone()
    if current and current["source"] == "olist" and source == "demo":
        raise ValueError(
            "Demo mode requires a separate database to protect the active Olist snapshot."
        )
    targets = [f"{schema}.{name}" for schema in ("bronze", "silver") for name in ORDER]
    targets += ["bronze.manifest"] + [f"gold.{name}" for name in SALES + MODELS + SIMULATION]
    conn.execute("TRUNCATE TABLE " + ", ".join(targets))


def load(conn: Any, table: str, csv: Path) -> None:
    """Names here and in export come only from the fixed lists above."""
    transfer(conn, f"COPY {table} FROM STDIN WITH (FORMAT CSV, HEADER TRUE)", csv)


def export(conn: Any, name: str, folder: Path) -> None:
    transfer(
        conn,
        f"COPY (SELECT * FROM gold.{name}) TO STDOUT WITH (FORMAT CSV, HEADER TRUE)",
        folder / f"{name}.csv",
        export=True,
    )


def build_sales(conn: Any, paths: dict, stage: Path, report: dict) -> None:
    initialize(conn, report["source"])
    for name in ORDER:
        logging.info("COPY bronze + silver %s", name)
        info = report["files"][name]
        load(conn, f"bronze.{name}", paths[name])
        load(conn, f"silver.{name}", stage / "silver" / f"{name}.csv")
        conn.execute(
            "INSERT INTO bronze.manifest VALUES (%s,%s,%s,%s,%s)",
            (info["file"], report["source"], report["loaded_at"], info["raw"], info["sha256"]),
        )
        for schema, key in (("bronze", "raw"), ("silver", "silver")):
            if (
                conn.execute(f"SELECT count(*) AS n FROM {schema}.{name}").fetchone()["n"]
                != info[key]
            ):
                raise ValueError(f"{schema}.{name} count mismatch")
    conn.execute(
        "INSERT INTO gold.run_info VALUES (%s,%s,%s,%s,%s)",
        tuple(report[k] for k in ("source", "as_of", "loaded_at", "service_z", "horizon")),
    )
    script(conn, "04_transform.sql")
    script(conn, "05_views.sql")
    for name in SALES:
        export(conn, name, stage / "gold")


def audit(conn: Any) -> dict:
    """Independently reconcile values before making the snapshot visible."""
    counts = {
        name: conn.execute(f"SELECT count(*) AS n FROM gold.{name}").fetchone()["n"]
        for name in SALES + MODELS + SIMULATION + VIEWS
    }
    checks = conn.execute("""
        WITH source_sales AS (
            SELECT count(DISTINCT order_id) AS n, count(*) AS qty, sum(price) AS revenue
            FROM silver.order_items JOIN silver.orders USING(order_id) WHERE order_status='delivered'
        )
        SELECT o.orders=s.n AND o.units=s.qty AND o.revenue=s.revenue AS source_sales,
               o.units=(SELECT sum(units) FROM gold.fact_daily_demand)
               AND o.revenue=(SELECT sum(revenue) FROM gold.fact_monthly_demand) AS sales_rollups,
               (SELECT sum(units) FROM gold.fact_purchase_demand)=
               (SELECT count(*) FROM silver.order_items JOIN silver.orders USING(order_id)
                  WHERE order_purchase_timestamp::date <= (SELECT as_of FROM gold.run_info)) AS gross_units,
               (SELECT count(*) FROM gold.fact_forecast WHERE split='future')=
               (SELECT count(DISTINCT product_id) FROM gold.fact_purchase_demand)*
               (SELECT horizon FROM gold.run_info) AS prediction_coverage,
               NOT EXISTS (SELECT 1 FROM gold.fact_replenishment CROSS JOIN gold.run_info
               WHERE NOT is_simulated OR (stock_status<>'insufficient_data' AND
                 (safety_stock IS NULL OR reorder_point IS NULL OR
                  abs(safety_stock - service_z*demand_std*sqrt(lead_time_days))>1e-6 OR
                  abs(reorder_point-avg_daily_demand*lead_time_days-safety_stock)>1e-6))) AS planning_math
        FROM gold.v_overview o CROSS JOIN source_sales s
    """).fetchone()
    checks["one_plan_per_sku"] = (
        counts["dim_product"] == counts["fact_replenishment"] == counts["fact_inventory_snapshot"]
    )
    if not all(checks.values()):
        raise ValueError(f"Warehouse reconciliation failed: {checks}")
    return {
        "gold": counts,
        "checks": checks,
        "overview": conn.execute("SELECT * FROM gold.v_overview").fetchone(),
        "inventory": conn.execute("""SELECT stock_status,count(*) AS products,sum(reorder_quantity) AS suggested
            FROM gold.fact_replenishment GROUP BY 1 ORDER BY 1""").fetchall(),
    }
