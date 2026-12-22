"""Protect raw exports and check the deterministic synthetic training fixture."""

from pathlib import Path

import pandas as pd
import pytest

from src.demo import generate_demo


def test_demo_protects_existing_source(tmp_path: Path) -> None:
    existing = tmp_path / "olist_orders_dataset.csv"
    existing.write_text("original data", encoding="utf-8")
    with pytest.raises(ValueError, match="overwrite"):
        generate_demo(tmp_path)
    assert existing.read_text(encoding="utf-8") == "original data"
    assert list(tmp_path.iterdir()) == [existing]


def test_demo_is_repeatable_and_payments_balance(tmp_path: Path) -> None:
    generate_demo(tmp_path)
    before = {path: path.read_bytes() for path in tmp_path.glob("*.csv")}
    generate_demo(tmp_path)
    assert len(before) == 9
    assert all(path.read_bytes() == contents for path, contents in before.items())

    sales = pd.read_csv(tmp_path / "olist_order_items_dataset.csv")
    payments = pd.read_csv(tmp_path / "olist_order_payments_dataset.csv")
    orders = pd.read_csv(tmp_path / "olist_orders_dataset.csv")
    assert orders["order_status"].eq("canceled").sum() == 1
    assert payments["payment_sequential"].max() > 1
    billed = (sales.price + sales.freight_value).groupby(sales.order_id).sum()
    paid = payments.groupby("order_id").payment_value.sum()
    pd.testing.assert_series_equal(billed.round(2), paid.round(2), check_names=False)
