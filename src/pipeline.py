"""Run with python -m src.pipeline. Real Olist is the default and never falls back to demo."""

import argparse
import json
import logging
import math
import os
import shutil
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import psycopg

from src import warehouse
from src.config import DATA, database_url
from src.db import connect
from src.demo import generate_demo
from src.forecasting import forecast
from src.ingestion import paths_for, stage
from src.inventory import plan_inventory


def publish(source: Path, dest: Path) -> None:
    """Replace a generated directory. Never merge stale exports from a previous run."""
    if dest.exists() and any(dest.iterdir()) and not (dest / ".supplychainiq").exists():
        raise ValueError(f"Refusing to overwrite an unmarked directory: {dest}")
    backup = source.parent / (dest.name + ".old")
    if dest.exists():
        dest.rename(backup)
    try:
        source.rename(dest)
    except OSError:
        if backup.exists():
            backup.rename(dest)
        raise


def run(
    data: Path = DATA,
    *,
    demo: bool = False,
    inspect: bool = False,
    dsn: str | None = None,
    horizon: int = 14,
    service_z: float = 1.65,
) -> dict:
    """Inspect originals, publish one consistent SQL snapshot and export its data products."""
    if not 1 <= horizon <= 90 or not math.isfinite(service_z) or service_z < 0:
        raise ValueError("Horizon must be 1..90 days and SERVICE_Z finite and non-negative")
    source = "demo" if demo else "olist"
    raw = data / "simulated" / "demo" if demo else data / "raw"
    if demo:
        generate_demo(raw)
    paths = paths_for(raw, source)
    if not inspect:
        dsn = dsn or database_url()
    report = {
        "source": source,
        "loaded_at": datetime.now(UTC).isoformat(),
        "horizon": horizon,
        "service_z": service_z,
    }
    with tempfile.TemporaryDirectory(dir=data, prefix=".sciq-") as directory:
        temp = Path(directory)
        out = temp / "processed"
        gold = out / "gold"
        sim = temp / "supply"
        gold.mkdir(parents=True)
        sim.mkdir()
        for folder in (out, sim):
            (folder / ".supplychainiq").write_text(source)
        report["files"] = stage(paths, out / "silver")
        end = date.fromisoformat(report["files"]["orders"]["last_delivered_purchase"])
        report["as_of"] = end.isoformat()
        if inspect:
            return report
        for dest in (data / "processed", data / "simulated" / "supply"):
            if dest.exists() and any(dest.iterdir()) and not (dest / ".supplychainiq").exists():
                raise ValueError(
                    f"Choose an empty output directory. Found unmarked data in {dest}."
                )
            marker = dest / ".supplychainiq"
            if demo and marker.is_file() and marker.read_text() == "olist":
                raise ValueError(
                    "Protecting Olist exports. Use --data-dir with a separate demo folder."
                )
        with connect(dsn) as conn:
            warehouse.build_sales(conn, paths, out, report)

            def read(name: str) -> pd.DataFrame:
                return pd.read_csv(
                    gold / f"{name}.csv", dtype={"product_id": str}, keep_default_na=False
                )

            ids = read("dim_product").product_id.tolist()
            models = forecast(read("fact_purchase_demand"), ids, end, horizon)
            planning = plan_inventory(
                read("fact_daily_demand"), ids, end, models["fact_forecast"], service_z
            )
            for name, df in (models | planning).items():
                path = gold / f"{name}.csv"
                df.to_csv(path, index=False)
                warehouse.load(conn, f"gold.{name}", path)
                if name in planning:
                    shutil.copyfile(path, sim / path.name)
            for view in warehouse.VIEWS:
                warehouse.export(conn, view, gold)
            report.update(warehouse.audit(conn))
            report["metrics"] = models["forecast_metrics"].to_dict(orient="records")
            (out / "report.json").write_text(json.dumps(report, indent=2, default=str))
        (data / "simulated").mkdir(exist_ok=True)
        publish(sim, data / "simulated" / "supply")
        publish(out, data / "processed")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate and use synthetic inputs in an isolated database.",
    )
    parser.add_argument(
        "--inspect", action="store_true", help="Validate and profile files without a database."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--horizon", type=int, default=os.getenv("FORECAST_HORIZON", "14"))
    parser.add_argument("--service-z", type=float, default=os.getenv("SERVICE_Z", "1.65"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    mode = os.getenv("DATA_MODE", "olist")
    if mode not in {"olist", "demo"}:
        parser.error("DATA_MODE must be olist or demo")
    try:
        result = run(
            args.data_dir,
            demo=args.demo or mode == "demo",
            inspect=args.inspect,
            horizon=args.horizon,
            service_z=args.service_z,
        )
        print(json.dumps(result, default=str, indent=2))
    except (ValueError, OSError, psycopg.Error) as exc:
        logging.error("Pipeline failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
