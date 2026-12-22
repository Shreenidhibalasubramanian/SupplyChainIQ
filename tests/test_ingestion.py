"""Check source contracts independently of PostgreSQL or the real download."""

from pathlib import Path

import pandas as pd
import pytest

from src.demo import generate_demo
from src.ingestion import clean, paths_for, read_raw, stage
from src.pipeline import run


@pytest.fixture
def inputs(tmp_path: Path) -> dict[str, Path]:
    generate_demo(tmp_path)
    return paths_for(tmp_path, "demo")


def test_absent_data_never_switches_to_demo(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="kaggle.com"):
        run(tmp_path, inspect=True)
    assert not (tmp_path / "simulated").exists()


def test_profile_and_provenance(tmp_path: Path):
    profile = run(tmp_path, demo=True, inspect=True)
    assert profile["source"] == "demo" and len(profile["files"]) == 9
    assert profile["files"]["orders"]["delivered_orders"] == 844
    assert len(profile["files"]["order_items"]["sha256"]) == 64
    with pytest.raises(ValueError, match="label"):
        paths_for(tmp_path / "simulated/demo", "olist")


def test_reordered_columns_refused(inputs):
    path = inputs["sellers"]
    pd.read_csv(path).iloc[:, ::-1].to_csv(path, index=False)
    with pytest.raises(ValueError, match="header"):
        read_raw("sellers", path)


def test_preserve_zip_and_missing_review(inputs):
    df = read_raw("customers", inputs["customers"])
    assert "01001" in set(clean("customers", df).customer_zip_code_prefix)
    reviews = clean("order_reviews", read_raw("order_reviews", inputs["order_reviews"]))
    assert reviews.review_comment_title.isna().all()
    assert pd.api.types.is_datetime64_any_dtype(reviews.review_creation_date)


def test_duplicate_identity_and_grain(inputs):
    items = read_raw("order_items", inputs["order_items"])
    repeat = pd.concat([items, items.iloc[:1]], ignore_index=True)
    assert len(clean("order_items", repeat)) == len(items)
    repeat.loc[len(items), "price"] = "999.99"
    with pytest.raises(ValueError, match="duplicate key"):
        clean("order_items", repeat)


@pytest.mark.parametrize(
    ("table", "column", "bad"),
    [
        ("orders", "order_purchase_timestamp", "2018-02-31 13:15:00"),
        ("orders", "order_delivered_customer_date", "2001-01-01 12:00:00"),
        ("order_items", "price", "-1"),
        ("order_items", "price", "24.456"),
        ("order_items", "order_item_id", "2.1"),
        ("orders", "customer_id", "  "),
        ("order_reviews", "review_score", "6"),
        ("geolocation", "geolocation_lat", "91"),
    ],
)
def test_bad_input_rejected(inputs, table, column, bad):
    raw = read_raw(table, inputs[table])
    raw.loc[0, column] = bad
    with pytest.raises(ValueError):
        clean(table, raw)


def test_missing_foreign_key(inputs, tmp_path):
    path = inputs["order_items"]
    bad = read_raw("order_items", path)
    bad.loc[0, "product_id"] = "MISSING"
    bad.to_csv(path, index=False)
    with pytest.raises(ValueError, match="orphan product_id"):
        stage(inputs, tmp_path / "clean")


def test_invalid_config(tmp_path):
    for settings in (dict(horizon=0), dict(service_z=-1), dict(service_z=float("nan"))):
        with pytest.raises(ValueError, match="Horizon"):
            run(tmp_path, inspect=True, **settings)


def test_demo_cannot_overwrite_olist_export(tmp_path):
    out = tmp_path / "processed"
    out.mkdir()
    (out / ".supplychainiq").write_text("olist")
    with pytest.raises(ValueError, match="Protecting Olist"):
        run(tmp_path, demo=True, dsn="unused")
    assert (out / ".supplychainiq").read_text() == "olist"


def test_invalid_column_count(inputs):
    path = inputs["sellers"]
    header, row, *_ = path.read_text().splitlines()
    path.write_text(header + "\n" + row + ",unexpected\n")
    with pytest.raises(ValueError, match="header"):
        read_raw("sellers", path)
