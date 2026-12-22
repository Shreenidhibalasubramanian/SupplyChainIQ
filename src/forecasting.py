"""Fixed-origin backtesting and daily forecasts for recorded purchase attempts."""

import logging
from datetime import date

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

LOGGER = logging.getLogger(__name__)
COHORT_SIZE = 50
TRAIN_DAYS = 180
MIN_HISTORY = 56
LOOKBACK = 28
METRIC_COLUMNS = ["model", "split", "observations", "mae", "rmse", "wape"]
FORECAST_COLUMNS = [
    "product_id",
    "forecast_date",
    "model",
    "split",
    "predicted_units",
    "actual_units",
    "is_selected",
]


def demand_history(
    daily: pd.DataFrame, products: list[str], as_of: date
) -> tuple[pd.DataFrame, pd.Index, pd.Timestamp]:
    """Validate daily grain, enforce the cutoff and retain a stable catalogue order."""
    end = pd.Timestamp(as_of).normalize()
    ids = pd.Index(products, name="product_id")
    if pd.isna(end) or ids.empty or ids.hasnans or not ids.is_unique:
        raise ValueError(
            "Provide a valid cutoff and a non-empty catalogue of unique, non-null product IDs"
        )
    data = daily[["product_id", "demand_date", "units"]].copy()
    data["demand_date"] = pd.to_datetime(data["demand_date"]).dt.normalize()
    data["units"] = pd.to_numeric(data["units"]).astype(float)
    if data.isna().any().any() or not data["product_id"].isin(ids).all():
        raise ValueError("Demand contains missing values or unknown products")
    if (data["units"] < 0).any() or not (data["units"] % 1 == 0).all():
        raise ValueError("Demand must contain non-negative whole units")
    if data.duplicated(["product_id", "demand_date"]).any():
        raise ValueError("Expected one demand row per product per day")
    observed = data.loc[(data["demand_date"] <= end) & (data["units"] > 0)]
    return observed, ids.sort_values(), end


def score(actual: np.ndarray, predicted: np.ndarray) -> dict[str, int | float | None]:
    """Pool product-day errors. WAPE is undefined when all observed units are zero."""
    if not actual.size or actual.shape != predicted.shape:
        raise ValueError("Expected equally shaped non-empty arrays")
    error = predicted.astype(float) - actual
    volume = float(np.abs(actual).sum())
    return {
        "observations": int(error.size),
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "wape": float(np.abs(error).sum() / volume) if volume else None,
    }


def _cohort(history: pd.DataFrame, train_end: pd.Timestamp) -> pd.Index:
    """Rank using training data alone, breaking ties by product ID."""
    training = history.loc[history["demand_date"] <= train_end]
    grouped = training.groupby("product_id", sort=True)
    age = (train_end - grouped["demand_date"].min()).dt.days + 1
    volume = grouped["units"].sum()
    return volume[age >= MIN_HISTORY].nlargest(COHORT_SIZE).index


def _features(history: np.ndarray, day: pd.Timestamp) -> np.ndarray:
    """One feature row per SKU. Columns of history end on the day before day."""
    return np.column_stack(
        (
            history[:, -1],
            history[:, -7],
            history[:, -14],
            history[:, -7:].mean(axis=1),
            history[:, -LOOKBACK:].mean(axis=1),
            np.full(len(history), day.dayofweek),
            np.full(len(history), day.month),
        )
    )


def _predict(
    panel: pd.DataFrame, first_purchase: pd.Series, days: pd.DatetimeIndex
) -> dict[str, np.ndarray]:
    """Fit one pooled forest and predict from one origin, without holdout actuals."""
    values = panel.to_numpy(dtype=float)
    features, targets = [], []
    for i in range(LOOKBACK, len(panel.columns)):
        # Skip windows reaching before that SKU's first observed purchase.
        active = (first_purchase <= panel.columns[i - LOOKBACK]).to_numpy()
        if active.any():
            features.append(_features(values[active, :i], panel.columns[i]))
            targets.append(values[active, i])

    forest = RandomForestRegressor(
        n_estimators=60, max_depth=10, min_samples_leaf=5, random_state=42, n_jobs=1
    )
    forest.fit(np.vstack(features), np.concatenate(targets))
    recursive = values.copy()
    for day in days:
        next_day = forest.predict(_features(recursive, day))
        recursive = np.column_stack((recursive, next_day))
    return {
        "moving_average": np.repeat(
            values[:, -LOOKBACK:].mean(axis=1, keepdims=True), len(days), axis=1
        ),
        "seasonal_naive": values[:, -7:][:, np.arange(len(days)) % 7],
        "random_forest": recursive[:, -len(days) :],
    }


def _rows(
    ids: pd.Index,
    days: pd.DatetimeIndex,
    model: str,
    split: str,
    predictions: np.ndarray,
    actual: np.ndarray | None = None,
) -> pd.DataFrame:
    """Convert a product × date matrix into database rows."""
    return pd.DataFrame(
        {
            "product_id": np.repeat(ids.to_numpy(), len(days)),
            "forecast_date": np.tile(days.date, len(ids)),
            "model": model,
            "split": split,
            "predicted_units": predictions.ravel(),
            "actual_units": actual.ravel() if actual is not None else np.nan,
            "is_selected": split == "future",
        }
    )


def forecast(
    daily: pd.DataFrame, products: list[str], as_of: date, horizon: int = 14
) -> dict[str, pd.DataFrame]:
    """Backtest three models on a fixed cohort and forecast all observed products.

    Pass all recorded order lines by purchase date, independent of final delivery
    status. Filtering on subsequent fulfillment would leak future information.
    """
    if type(horizon) is not int or horizon < 1:
        raise ValueError("horizon must be a positive number of days")
    history, _, end = demand_history(daily, products, as_of)
    train_end = end - pd.Timedelta(days=2 * horizon)
    cohort = _cohort(history, train_end)
    first = history.groupby("product_id")["demand_date"].min()
    future = pd.date_range(end + pd.Timedelta(days=1), periods=horizon)
    outputs, metrics = [], []

    if len(cohort):
        wide = (
            history[history["product_id"].isin(cohort)]
            .pivot(index="product_id", columns="demand_date", values="units")
            .reindex(cohort)
        )
        winner = None
        for split, origin in [
            ("validation", train_end),
            ("test", end - pd.Timedelta(days=horizon)),
            ("future", end),
        ]:
            past = pd.date_range(end=origin, periods=TRAIN_DAYS)
            days = pd.date_range(origin + pd.Timedelta(days=1), periods=horizon)
            predictions = _predict(wide.reindex(columns=past).fillna(0), first.loc[cohort], days)
            if split == "future":
                outputs.append(_rows(cohort, days, winner, split, predictions[winner]))
                break
            actual = wide.reindex(columns=days).fillna(0).to_numpy(dtype=float)
            for model, values in predictions.items():
                metrics.append({"model": model, "split": split, **score(actual, values)})
                outputs.append(_rows(cohort, days, model, split, values, actual))
            if split == "validation":
                # Baselines appear first, so an exact tie prefers the simpler model.
                winner = min(metrics, key=lambda row: row["mae"])["model"]
            for table in outputs[-len(predictions) :]:
                table["is_selected"] = table["model"] == winner
        LOGGER.info("Evaluated %d products. Validation winner: %s", len(cohort), winner)
    else:
        LOGGER.warning("No eligible cohort for backtesting. Using observed means where possible.")

    # Vectorised fallback avoids a dense all-catalogue calendar. Never-ordered IDs get no forecast.
    other = first.index.difference(cohort)
    if len(other):
        recent = history.loc[history["demand_date"] > end - pd.Timedelta(days=LOOKBACK)]
        totals = recent.groupby("product_id")["units"].sum().reindex(other, fill_value=0)
        observed = ((end - first.loc[other]).dt.days + 1).clip(upper=LOOKBACK)
        means = (totals / observed).to_numpy()
        outputs.append(
            _rows(
                other,
                future,
                "moving_average",
                "future",
                np.repeat(means[:, None], horizon, axis=1),
            )
        )
    return {
        "fact_forecast": pd.concat(outputs, ignore_index=True)
        if outputs
        else pd.DataFrame(columns=FORECAST_COLUMNS),
        "forecast_metrics": pd.DataFrame(metrics, columns=METRIC_COLUMNS),
    }
