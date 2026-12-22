"""Read-only acceptance checks against the currently configured warehouse."""

import json

from fastapi.testclient import TestClient

from api.main import app
from src.config import ROOT, database_url
from src.db import connect
from src.warehouse import audit


def verify() -> dict:
    """Compare HTTP, SQL and warehouse invariants. Require a completed snapshot."""
    with connect(database_url()) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        version = conn.execute("SELECT version() AS engine").fetchone()["engine"]
        summary = audit(conn)
        sku = conn.execute("""SELECT product_id FROM gold.fact_forecast
            WHERE split='test' ORDER BY product_id LIMIT 1""").fetchone()
        if not sku:
            raise ValueError("Need at least one testable product to verify model comparison")
        queries = (ROOT / "sql/06_analysis.sql").read_text().split(";")
        row_counts = [len(conn.execute(q).fetchall()) for q in queries if q.strip()]
    with TestClient(app) as client:
        statuses = {}
        for endpoint in [
            "/health",
            "/products",
            "/analytics/overview",
            "/analytics/product-performance",
            "/analytics/sales-trends",
            "/forecast/" + sku["product_id"],
            "/inventory/status",
            "/inventory/recommendations",
            "/suppliers/performance",
            "/docs",
            "/openapi.json",
            "/",
        ]:
            response = client.get(endpoint)
            response.raise_for_status()
            statuses[endpoint] = response.status_code
            if endpoint == "/analytics/overview":
                data = response.json()
                if (
                    round(data["revenue"], 2) != round(float(summary["overview"]["revenue"]), 2)
                    or data["orders"] != summary["overview"]["orders"]
                ):
                    raise ValueError("API totals disagree with PostgreSQL")
            if endpoint in {
                "/inventory/status",
                "/suppliers/performance",
                "/inventory/recommendations",
            }:
                if not all(row["is_simulated"] for row in response.json()["items"]):
                    raise ValueError("Simulation provenance missing")
            if endpoint.startswith("/forecast/") and len(response.json()["metrics"]) != 6:
                raise ValueError("Forecast scores missing")
        source = client.get("/health").json()["meta"]
    return {
        "engine": version,
        "meta": source,
        "requests": statuses,
        "sql_rows": row_counts,
        **summary,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), default=str, indent=2))
