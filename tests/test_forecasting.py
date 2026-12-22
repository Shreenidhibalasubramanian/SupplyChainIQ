"""Fixed-origin model comparisons on deliberately small, synthetic sequences."""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from src.forecasting import forecast, score

END = date(2024, 6, 30)


def weekly() -> pd.DataFrame:
    """A repeating weekly pattern with a known best seasonal prediction."""
    days = pd.date_range(end=END, periods=112)
    return pd.DataFrame({"product_id": "sku", "demand_date": days, "units": days.dayofweek + 1})


def test_metrics_and_zero_volume() -> None:
    metrics = score(np.array([1, 0, 3]), np.array([3, 0, 2]))
    assert metrics["mae"] == 1
    assert metrics["rmse"] == pytest.approx((5 / 3) ** 0.5)
    assert metrics["wape"] == 0.75
    assert metrics["observations"] == 3
    assert score(np.zeros(4), np.ones(4))["wape"] is None
    with pytest.raises(ValueError):
        score(np.zeros(4), np.ones(3))


def test_fixed_origins_selection_and_actuals() -> None:
    data = weekly()
    run = forecast(data, ["sku"], END)
    table = run["fact_forecast"]
    scores = run["forecast_metrics"]
    assert table.groupby("split").size().to_dict() == {
        "validation": 42,
        "test": 42,
        "future": 14,
    }
    assert set(scores["model"]) == {"seasonal_naive", "moving_average", "random_forest"}
    assert len(scores) == 6 and scores["observations"].eq(14).all()
    assert scores.loc[scores["model"] == "seasonal_naive", "mae"].eq(0).all()
    chosen = table.loc[table["is_selected"]]
    assert chosen["model"].eq("seasonal_naive").all()
    assert chosen["forecast_date"].is_unique
    assert chosen["forecast_date"].min() == END - timedelta(days=27)
    assert chosen["forecast_date"].max() == END + timedelta(days=14)
    assert chosen.loc[chosen["split"] == "future", "actual_units"].isna().all()
    assert chosen.loc[chosen["split"] == "test", "actual_units"].tolist() == list(range(1, 8)) * 2


def test_test_period_actuals_cannot_leak_into_predictions() -> None:
    original = weekly()
    changed = original.copy()
    changed.loc[changed.index[-14:], "units"] = 5000
    before, after = [forecast(df, ["sku"], END)["fact_forecast"] for df in (original, changed)]
    mask = before["split"] != "future"
    check = ["product_id", "forecast_date", "model", "predicted_units", "is_selected"]
    pd.testing.assert_frame_equal(before.loc[mask, check], after.loc[mask, check])
    assert after.loc[after["split"] == "test", "actual_units"].eq(5000).all()


def test_cutoff_cold_start_and_zero_fill() -> None:
    data = pd.DataFrame(
        {
            "product_id": ["new", "new", "new"],
            "demand_date": [END - timedelta(days=3), END, END + timedelta(days=1)],
            "units": [2, 1, 1000],
        }
    )
    result = forecast(data, ["new", "unseen"], END, horizon=3)
    assert result["forecast_metrics"].empty
    future = result["fact_forecast"]
    assert future["product_id"].tolist() == ["new"] * 3
    assert future["predicted_units"].eq(0.75).all()


@pytest.mark.parametrize("bad_units", [-1, 2.5, np.nan, np.inf])
def test_bad_sales_rejected(bad_units: float) -> None:
    data = weekly().astype({"units": float})
    data.loc[0, "units"] = bad_units
    with pytest.raises(ValueError):
        forecast(data, ["sku"], END)


def test_duplicate_grain_unknown_products_and_invalid_horizon() -> None:
    data = weekly()
    with pytest.raises(ValueError, match="one demand row"):
        forecast(pd.concat([data, data]), ["sku"], END)
    with pytest.raises(ValueError, match="unknown products"):
        forecast(data, ["wrong"], END)
    with pytest.raises(ValueError, match="horizon"):
        forecast(data, ["sku"], END, horizon=0)


def test_sensitivity_reselects_at_each_calendar_cutoff() -> None:
    from scripts.sensitivity import CUTOFFS, evaluate

    dates = pd.date_range("2018-01-01", "2018-08-01")
    data = pd.DataFrame({"product_id": "sku", "demand_date": dates, "units": dates.dayofweek + 1})
    # This large August event must not affect any of the earlier folds.
    data.loc[data.index[-1], "units"] = 10000
    table = evaluate(data)
    assert len(table) == 18
    test = table.loc[table["is_selected"] & table["split"].eq("test")]
    assert test["as_of"].tolist() == list(CUTOFFS)
    assert test["actual_units"].eq(56).all()
    assert test["model"].eq("seasonal_naive").all()
    assert test["mae"].eq(0).all()
    with pytest.raises(ValueError, match="does not reach"):
        evaluate(data.iloc[:10])
