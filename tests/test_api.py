"""Contract checks use an isolated demo warehouse, never the live Olist database."""

import pytest
from fastapi.testclient import TestClient

from api import main


@pytest.fixture
def client(warehouse):
    """The shared warehouse fixture sets DATABASE_URL to a disposable database."""
    with TestClient(main.app) as browser:
        yield browser


def test_openapi_and_dashboard():
    with TestClient(main.app) as browser:
        assert "SupplyChainIQ" in browser.get("/").text
        assert browser.get("/assets/app.js").status_code == 200
        assert browser.get("/assets/style.css").status_code == 200
        assert browser.get("/docs").status_code == 200
        paths = browser.get("/openapi.json").json()["paths"]
        assert "/forecast/{product_id}" in paths
        assert all(list(methods) == ["get"] for methods in paths.values())


def test_unavailable_database_is_sanitized(monkeypatch):
    def offline(*args, **kwargs):
        raise main.psycopg.OperationalError("sensitive connection information")

    monkeypatch.setattr(main, "database_url", lambda: "offline")
    monkeypatch.setattr(main, "connect", offline)
    response = TestClient(main.app).get("/health")
    assert response.status_code == 503
    assert "sensitive" not in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/products?limit=0",
        "/products?limit=201",
        "/products?offset=-1",
        "/analytics/product-performance?sort=bogus",
        "/analytics/sales-trends?grain=hour",
        "/analytics/sales-trends?start=2022-01-03&end=2022-01-01",
        "/forecast/abc?history_days=0",
        "/inventory/status?status=unknown",
    ],
)
def test_invalid_requests_without_postgres(path):
    main.app.dependency_overrides[main.snapshot] = lambda: None
    try:
        assert TestClient(main.app).get(path).status_code == 422
    finally:
        del main.app.dependency_overrides[main.snapshot]


def get(client, path, **params):
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["meta"]["source"] == "demo"
    return data


def test_catalog_navigation(client):
    assert get(client, "/health")["database"] == "connected"
    first = get(client, "/products", limit=1)
    sku = first["items"][0]["product_id"]
    assert get(client, "/products", limit=1, offset=1)["items"][0]["product_id"] != sku
    assert get(client, "/products", offset=first["total"])["items"] == []
    assert get(client, "/products", q=sku)["items"][0]["product_id"] == sku
    assert get(client, "/products", q="' OR true --")["total"] == 0


def test_analytics_reconciles(client):
    overview = get(client, "/analytics/overview")
    trends = get(client, "/analytics/sales-trends", limit=200)
    for key in ["units", "revenue", "orders"]:
        assert sum(row[key] for row in trends["items"]) == pytest.approx(overview[key])
    assert sum(row["revenue"] for row in overview["categories"]) == pytest.approx(
        overview["revenue"]
    )
    assert overview["average_order_value"] == pytest.approx(
        overview["revenue"] / overview["orders"], abs=0.005
    )
    top = get(client, "/analytics/product-performance", sort="top", limit=1)
    slow = get(client, "/analytics/product-performance", sort="slow", limit=1)
    assert top["items"][0]["units"] >= slow["items"][0]["units"]
    day = get(client, "/analytics/sales-trends", grain="day", limit=1)["items"][0]
    single = get(
        client,
        "/analytics/sales-trends",
        grain="day",
        start=day["period"],
        end=day["period"],
    )
    assert single["items"] == [day]


def test_forecast_api(client):
    sku = get(client, "/analytics/product-performance")["items"][0]["product_id"]
    data = get(client, "/forecast/" + sku, history_days=14)
    assert 0 < len(data["history"]) <= 14
    future = [row for row in data["forecasts"] if row["split"] == "future"]
    assert len(future) == data["meta"]["horizon"]
    assert all(row["actual_units"] is None and row["predicted_units"] >= 0 for row in future)
    assert {m["split"] for m in data["metrics"]} == {"test", "validation"}
    assert client.get("/forecast/__unknown_id__").status_code == 404


def test_simulation_api(client):
    status = get(client, "/inventory/status")
    assert sum(status["status_counts"].values()) == status["total"]
    value = status["items"][0]["stock_status"]
    subset = get(client, "/inventory/status", status=value)
    assert subset["total"] == status["status_counts"][value]
    orders = get(client, "/inventory/recommendations")
    assert all(item["reorder_quantity"] > 0 for item in orders["items"])
    assert orders["total_reorder_units"] == status["total_reorder_units"]
    suppliers = get(client, "/suppliers/performance")
    assert suppliers["items"]
    for rows in [status, orders, suppliers]:
        assert all(row["is_simulated"] for row in rows["items"])


def test_offline_snapshot(warehouse, tmp_path):
    from dashboard.build_offline import build

    target = tmp_path / "snapshot.html"
    build(target)
    result = target.read_text(encoding="utf-8")
    assert "/assets/" not in result
    assert "window.SUPPLYCHAIN_SNAPSHOT=" in result
    assert "/forecast/" in result
    assert '"source":"demo"' in result


def test_power_bi_contract_matches_gold():
    """Catch renamed or misspelled Gold columns before a Power BI refresh."""
    import json
    import re
    from pathlib import Path

    from src.warehouse import MODELS, SALES, SIMULATION

    root = Path(__file__).resolve().parents[1]
    dashboard = root / "dashboard"
    assert json.loads((dashboard / "theme.json").read_text())["dataColors"]
    loader = (dashboard / "Gold.pq").read_text()
    ddl = (root / "sql" / "03_gold.sql").read_text()
    tables = set(SALES + SIMULATION + MODELS)
    for name in tables:
        assert f'"{name}"' in loader
    dax = (dashboard / "measures.dax").read_text()
    pairs = re.findall(r"\b(\w+)\[(\w+)\]", dax)
    assert pairs
    for name, field in pairs:
        assert name in tables
        body = re.search(rf"TABLE gold\.{name}\s*\((.*?)\);", ddl, re.DOTALL)
        assert body is not None
        assert re.search(rf"\b{field}\b", body.group(1)), f"Missing {name}.{field}"
