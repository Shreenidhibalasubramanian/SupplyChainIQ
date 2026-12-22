"""Integration checks with a real SQL engine and local synthetic source files."""

import json
from pathlib import Path

import pytest

from src import warehouse as wh
from src.db import connect
from src.pipeline import run

pytestmark = pytest.mark.integration


def test_sales_against_source_and_repeated_refresh(warehouse, tmp_path):
    with connect(warehouse) as conn:
        old = wh.audit(conn)
    report = run(tmp_path, dsn=warehouse, demo=True)
    assert report["gold"] == old["gold"]
    assert report["overview"] == old["overview"]
    assert report["overview"]["orders"] == 844
    assert report["gold"]["fact_order_items"] == 1111
    assert all(report["checks"].values())
    assert len(list((tmp_path / "processed/gold").glob("*.csv"))) == 26
    assert len(list((tmp_path / "processed/silver").glob("*.csv"))) == 9
    assert len(list((tmp_path / "simulated/supply").glob("*.csv"))) == 4
    meta = json.loads((tmp_path / "processed/report.json").read_text())
    assert meta["files"]["orders"]["raw"] == 845
    with connect(warehouse) as conn:
        assert (
            conn.execute("SELECT count(*) n FROM bronze.manifest WHERE source='demo'").fetchone()[
                "n"
            ]
            == 9
        )
        assert (
            conn.execute("SELECT sum(units) n FROM gold.fact_purchase_demand").fetchone()["n"]
            == 1112
        )
        assert conn.execute("SELECT count(*) n FROM gold.v_order_context").fetchone()["n"] == 844
        assert (
            conn.execute(
                "SELECT count(*) n FROM gold.fact_orders WHERE order_id='DEMO-00009'"
            ).fetchone()["n"]
            == 0
        )
        assert (
            conn.execute(
                "SELECT units FROM gold.v_product_performance WHERE product_id='SKU-014'"
            ).fetchone()["units"]
            == 0
        )


def test_rollback_protects_published_snapshot(warehouse, monkeypatch, tmp_path: Path):
    with connect(warehouse) as conn:
        before = conn.execute("SELECT * FROM gold.run_info").fetchone()

    def abort_after_copy(*args, **kwargs):
        raise ValueError("deliberate audit failure")

    monkeypatch.setattr(wh, "audit", abort_after_copy)
    with pytest.raises(ValueError, match="deliberate"):
        run(tmp_path, dsn=warehouse, demo=True)
    assert not (tmp_path / "processed").exists()
    with connect(warehouse) as conn:
        assert before == conn.execute("SELECT * FROM gold.run_info").fetchone()
        assert conn.execute("SELECT count(*) n FROM gold.fact_orders").fetchone()["n"] == 844


def test_demo_cannot_replace_real_snapshot(warehouse):
    with pytest.raises(ValueError, match="separate database"), connect(warehouse) as conn:
        conn.execute("UPDATE gold.run_info SET source='olist'")
        wh.initialize(conn, "demo")
    with connect(warehouse) as conn:
        assert conn.execute("SELECT source FROM gold.run_info").fetchone()["source"] == "demo"


def test_manifest_and_date_keys(warehouse):
    with connect(warehouse) as conn:
        assert conn.execute("SELECT sum(row_count) n FROM bronze.manifest").fetchone()["n"] > 2000
        assert (
            conn.execute("""SELECT count(*) n FROM gold.fact_forecast f
            LEFT JOIN gold.dim_date d ON f.forecast_date=d.calendar_date WHERE d.calendar_date IS NULL""").fetchone()[
                "n"
            ]
            == 0
        )
        assert (
            conn.execute(
                "SELECT count(*) n FROM gold.fact_forecast WHERE split='future'"
            ).fetchone()["n"]
            == 13 * 14
        )
        assert conn.execute("SELECT count(*) n FROM gold.forecast_metrics").fetchone()["n"] == 6
        assert (
            conn.execute(
                "SELECT count(*) n FROM gold.fact_replenishment WHERE is_simulated"
            ).fetchone()["n"]
            == 14
        )
        assert (
            conn.execute(
                "SELECT count(DISTINCT stock_status) n FROM gold.fact_replenishment"
            ).fetchone()["n"]
            == 5
        )
