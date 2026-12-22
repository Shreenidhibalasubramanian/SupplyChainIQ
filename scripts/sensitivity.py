"""Repeat the fixed protocol at three earlier month ends, leaving production selection alone."""

import argparse
from datetime import date
from pathlib import Path

import pandas as pd

from src.config import DATA
from src.forecasting import forecast

CUTOFFS = (date(2018, 5, 31), date(2018, 6, 30), date(2018, 7, 31))
HORIZON = 14


def evaluate(daily: pd.DataFrame) -> pd.DataFrame:
    """Rebuild the eligible cohort and select a model independently at each cutoff."""
    history = daily[["product_id", "demand_date", "units"]].copy()
    history["demand_date"] = pd.to_datetime(history["demand_date"])
    results = []
    for cutoff in CUTOFFS:
        if history.empty or history["demand_date"].max() < pd.Timestamp(cutoff):
            raise ValueError(f"History does not reach {cutoff}. Check the purchase-demand export.")
        past = history.loc[history["demand_date"] <= pd.Timestamp(cutoff)]
        run = forecast(past, past["product_id"].unique().tolist(), cutoff, HORIZON)
        if run["forecast_metrics"].empty:
            raise ValueError(f"No eligible training cohort at {cutoff}")
        rows = run["fact_forecast"]
        scored = rows.loc[rows["split"].isin(["validation", "test"])]
        detail = scored.groupby(["split", "model"], as_index=False).agg(
            products=("product_id", "nunique"),
            actual_units=("actual_units", "sum"),
            predicted_units=("predicted_units", "sum"),
            is_selected=("is_selected", "all"),
        )
        scores = run["forecast_metrics"].merge(detail, on=["split", "model"], validate="1:1")
        scores.insert(0, "as_of", cutoff)
        results.append(scores)
    return pd.concat(results, ignore_index=True)


def main() -> None:
    """Read the order-attempt export and write one independent sensitivity CSV."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=DATA / "processed/gold/fact_purchase_demand.csv"
    )
    parser.add_argument("--output", type=Path, default=DATA / "processed/sensitivity.csv")
    options = parser.parse_args()
    if not options.input.is_file():
        parser.error(f"Missing {options.input}. Run the Olist pipeline first.")
    if options.input.resolve() == options.output.resolve():
        parser.error("Choose a separate output file. The purchase-demand export is read-only.")
    daily = pd.read_csv(options.input, dtype={"product_id": "string"})
    scores = evaluate(daily)
    options.output.parent.mkdir(exist_ok=True, parents=True)
    scores.to_csv(options.output, index=False)
    print(scores.loc[scores["split"] == "test"].to_string(index=False))
    print(f"Saved {len(scores)} validation and test rows to {options.output}")


if __name__ == "__main__":
    main()
