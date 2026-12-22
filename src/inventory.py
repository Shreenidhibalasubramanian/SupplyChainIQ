"""Replenishment scenarios. All supplier and stock inputs are explicitly simulated."""

import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .forecasting import demand_history

WINDOW = 90
MIN_DAYS = 28
REVIEW_DAYS = 7
SEED = 2026


def _suppliers(end: date, rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate fictional vendors and completed receipts with no Olist seller mapping."""
    suppliers, deliveries = [], []
    for i, lead in enumerate((3, 5, 6, 8, 10, 12), start=1):
        supplier = f"SIM-{i:02d}"
        suppliers.append(
            {
                "supplier_id": supplier,
                "supplier_name": f"Simulated supplier {i}",
                "lead_time_days": lead,
                "is_simulated": True,
            }
        )
        for j in range(12):
            ordered = end - timedelta(days=20 + 10 * j)
            expected = ordered + timedelta(days=lead)
            deliveries.append(
                {
                    "delivery_id": f"{supplier}-{j + 1:02d}",
                    "supplier_id": supplier,
                    "ordered_date": ordered,
                    "expected_date": expected,
                    "received_date": expected + timedelta(days=int(rng.integers(-2, 5))),
                    "is_simulated": True,
                }
            )
    return pd.DataFrame(suppliers), pd.DataFrame(deliveries)


def _demand_stats(history: pd.DataFrame, ids: pd.Index, end: pd.Timestamp) -> pd.DataFrame:
    """Count calendar days including gaps without materialising a dense SKU calendar."""
    first = history.groupby("product_id")["demand_date"].min().reindex(ids)
    days = ((end - first).dt.days + 1).clip(upper=WINDOW).fillna(0).astype(int)
    recent = history.loc[history["demand_date"] > end - pd.Timedelta(days=WINDOW)]
    grouped = recent.assign(squared=recent["units"] ** 2).groupby("product_id")
    totals = grouped[["units", "squared"]].sum().reindex(ids, fill_value=0)
    mean = totals["units"] / days.where(days > 0)
    # Algebraically identical to sample variance over daily units including zero days.
    variance = (totals["squared"] - totals["units"] * mean) / (days - 1).where(days > 1)
    return pd.DataFrame(
        {
            "observed_days": days,
            "avg_daily_demand": mean,
            "demand_std": np.sqrt(variance.clip(lower=0)),
        }
    )


def _forecast_totals(
    forecasts: pd.DataFrame, ids: pd.Index, end: pd.Timestamp
) -> tuple[pd.Series, int]:
    """Reject duplicate or invalid predictions. Withhold totals for incomplete SKUs."""
    future = forecasts.loc[
        (forecasts["split"] == "future") & forecasts["is_selected"].eq(True),
        ["product_id", "forecast_date", "predicted_units"],
    ].copy()
    if future.empty:
        return pd.Series(np.nan, index=ids), 0
    future["forecast_date"] = pd.to_datetime(future["forecast_date"])
    units = pd.to_numeric(future["predicted_units"]).astype(float)
    if not np.isfinite(units).all() or (units < 0).any():
        raise ValueError("Selected forecasts must have finite non-negative units")
    if future.duplicated(["product_id", "forecast_date"]).any():
        raise ValueError("Multiple forecasts selected per product and day")
    if not future["product_id"].isin(ids).all() or future["forecast_date"].isna().any():
        raise ValueError("Unknown products or missing dates in forecasts")
    horizon = future["forecast_date"].nunique()
    expected = pd.date_range(end + pd.Timedelta(days=1), periods=horizon)
    if not future["forecast_date"].isin(expected).all():
        raise ValueError("Forecast dates must follow the snapshot date without gaps")
    totals = units.groupby(future["product_id"]).sum(min_count=horizon).reindex(ids)
    return totals, horizon


def recommend(
    observed_days: int,
    avg_daily_demand: float,
    demand_std: float,
    forecast_units: float,
    horizon: int,
    lead_time_days: int | None,
    on_hand: int,
    inventory_position: int,
    service_z: float = 1.65,
) -> dict[str, int | float | str | None]:
    """Apply a continuous reorder trigger and a seven-day order-up-to buffer."""
    if not math.isfinite(service_z) or service_z < 0:
        raise ValueError("service_z must be finite and non-negative")
    if any(not math.isfinite(value) for value in (on_hand, observed_days, inventory_position)):
        raise ValueError("Physical stock, position and history length must be finite")
    if on_hand < 0 or observed_days < 0:
        raise ValueError("on_hand and observed_days cannot be negative")
    inputs = (avg_daily_demand, demand_std, forecast_units, lead_time_days, horizon)
    if (
        observed_days < MIN_DAYS
        or any(pd.isna(v) or not math.isfinite(v) or v < 0 for v in inputs)
        or not lead_time_days
        or not horizon
    ):
        return {
            "safety_stock": None,
            "reorder_point": None,
            "days_remaining": None,
            "reorder_quantity": None,
            "stock_status": "insufficient_data",
        }
    safety = service_z * demand_std * math.sqrt(lead_time_days)
    lead_demand = avg_daily_demand * lead_time_days
    trigger = lead_demand + safety
    daily_rate = max(avg_daily_demand, forecast_units / horizon)
    target = safety + daily_rate * (lead_time_days + REVIEW_DAYS)
    if inventory_position < lead_demand or (inventory_position <= 0 and daily_rate > 0):
        status = "critical"
    elif inventory_position <= trigger and daily_rate > 0:
        status = "reorder_soon"
    elif inventory_position > 2 * target:
        status = "excess"
    else:
        status = "healthy"
    quantity = (
        math.ceil(target - inventory_position) if status in {"critical", "reorder_soon"} else 0
    )
    return {
        "safety_stock": safety,
        "reorder_point": trigger,
        "days_remaining": on_hand / avg_daily_demand if avg_daily_demand else None,
        "reorder_quantity": quantity,
        "stock_status": status,
    }


def plan_inventory(
    daily: pd.DataFrame,
    products: list[str],
    as_of: date,
    forecasts: pd.DataFrame,
    service_z: float = 1.65,
) -> dict[str, pd.DataFrame]:
    """Combine retrospective delivered-unit statistics with gross demand forecasts.

    Use the same calendar cutoff for both. The simulated scenario is a retrospective
    calculation, not a reconstruction of stock or open orders available on that date.
    """
    history, ids, end = demand_history(daily, products, as_of)
    stats = _demand_stats(history, ids, end)
    stats["forecast_units"], horizon = _forecast_totals(forecasts, ids, end)
    rng = np.random.default_rng(SEED)
    suppliers, deliveries = _suppliers(end.date(), rng)
    assignment = suppliers.iloc[rng.integers(len(suppliers), size=len(ids))]
    lead = assignment["lead_time_days"].to_numpy()
    mean = stats["avg_daily_demand"].fillna(0).to_numpy()
    # Synthetic coverage spanning shortages and overstock, independent of Olist sellers.
    upper = np.ceil(mean * (lead + REVIEW_DAYS) * 4).astype(int) + 2
    on_hand = rng.integers(0, upper)
    on_order = (rng.random(len(ids)) < 0.25) * np.ceil(mean * lead).astype(int)
    backorders = ((mean > 0) & (rng.random(len(ids)) < 0.05)).astype(int)
    position = on_hand + on_order - backorders
    snapshot = pd.DataFrame(
        {
            "product_id": ids,
            "snapshot_date": end.date(),
            "supplier_id": assignment["supplier_id"].to_numpy(),
            "on_hand": on_hand,
            "on_order": on_order,
            "backorders": backorders,
            "inventory_position": position,
            "is_simulated": True,
        }
    )
    decisions = [
        recommend(
            row.observed_days,
            row.avg_daily_demand,
            row.demand_std,
            row.forecast_units,
            horizon,
            int(lead[i]),
            int(on_hand[i]),
            int(position[i]),
            service_z,
        )
        for i, row in enumerate(stats.itertuples())
    ]
    plans = pd.concat(
        [
            snapshot[["product_id", "snapshot_date"]],
            stats.reset_index(drop=True),
            pd.DataFrame({"lead_time_days": lead}),
            pd.DataFrame(decisions),
        ],
        axis=1,
    )
    plans["reorder_quantity"] = plans["reorder_quantity"].astype("Int64")
    plans["is_simulated"] = True
    return {
        "dim_supplier": suppliers,
        "fact_supplier_delivery": deliveries,
        "fact_inventory_snapshot": snapshot,
        "fact_replenishment": plans,
    }
