"""Inventory math, edge conditions, and scenario provenance."""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from src.forecasting import forecast
from src.inventory import plan_inventory, recommend

END = date(2024, 4, 1)


def test_manual_example_and_forecast_buffer() -> None:
    plan = recommend(90, 10, 4, 168, 14, 9, 50, 80)
    assert plan["safety_stock"] == pytest.approx(19.8)
    assert plan["reorder_point"] == pytest.approx(109.8)
    assert plan["days_remaining"] == 5
    assert plan["reorder_quantity"] == 132
    assert plan["stock_status"] == "critical"
    assert recommend(90, 10, 4, 168, 14, 9, 50, 80, 2)["safety_stock"] == 24


@pytest.mark.parametrize(
    ("position", "status", "qty"),
    [
        (-1, "critical", 213),
        (90, "reorder_soon", 122),
        (109, "reorder_soon", 103),
        (110, "healthy", 0),
        (424, "excess", 0),
    ],
)
def test_classification(position: int, status: str, qty: int) -> None:
    plan = recommend(90, 10, 4, 168, 14, 9, 50, position)
    assert (plan["stock_status"], plan["reorder_quantity"]) == (status, qty)


def test_missing_history_lead_time_or_forecast_withholds_order() -> None:
    for days, lead, predicted in [
        (27, 9, 100),
        (90, None, 100),
        (90, 0, 100),
        (90, 9, np.nan),
    ]:
        plan = recommend(days, 10, 4, predicted, 14, lead, 50, 80)
        assert plan["stock_status"] == "insufficient_data"
        assert plan["reorder_quantity"] is None
    with pytest.raises(ValueError, match="service_z"):
        recommend(90, 10, 4, 168, 14, 9, 50, 80, service_z=-1)
    idle = recommend(90, 0, 0, 0, 14, 5, 0, 0)
    assert idle["reorder_quantity"] == 0 and idle["days_remaining"] is None


def test_sparse_zero_days_reproducibility_and_simulation_flags() -> None:
    daily = pd.DataFrame(
        {
            "product_id": ["a", "a", "b"],
            "demand_date": [END - timedelta(days=99), END, END],
            "units": [50, 9, 1],
        }
    )
    products = ["a", "b", "c"]
    future = forecast(daily, products, END)["fact_forecast"]
    result = plan_inventory(daily, products, END, future)
    second = plan_inventory(daily, products[::-1], END, future)
    for name, table in result.items():
        pd.testing.assert_frame_equal(table, second[name])
        assert table["is_simulated"].all()
    deliveries = result["fact_supplier_delivery"]
    assert len(deliveries) == 72 and deliveries["delivery_id"].is_unique
    assert (deliveries["received_date"] <= END).all()
    assert (deliveries["received_date"] > deliveries["ordered_date"]).all()
    stock = result["fact_inventory_snapshot"]
    assert (stock["inventory_position"] == stock.on_hand + stock.on_order - stock.backorders).all()
    plans = result["fact_replenishment"].set_index("product_id")
    assert plans.loc["a", "observed_days"] == 90
    assert plans.loc["a", "avg_daily_demand"] == pytest.approx(0.1)
    assert plans.loc["a", "demand_std"] == pytest.approx(np.std([0] * 89 + [9], ddof=1))
    assert plans.loc[["b", "c"], "stock_status"].eq("insufficient_data").all()
    assert plans.loc[["b", "c"], "reorder_quantity"].isna().all()
    assert pd.isna(plans.loc["c", "forecast_units"])


def test_invalid_or_duplicate_forecasts_fail_closed() -> None:
    data = pd.DataFrame({"product_id": ["a"], "demand_date": [END], "units": [1]})
    future = forecast(data, ["a"], END)["fact_forecast"]
    with pytest.raises(ValueError, match="Multiple forecasts"):
        plan_inventory(data, ["a"], END, pd.concat([future, future]))
    future.loc[0, "predicted_units"] = -1
    with pytest.raises(ValueError, match="non-negative"):
        plan_inventory(data, ["a"], END, future)
