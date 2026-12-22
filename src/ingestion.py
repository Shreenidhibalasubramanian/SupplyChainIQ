"""Inspect Olist CSVs before publication. Keep the original ZIP extracts unchanged."""

import hashlib
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import KAGGLE
from src.contract import HEADERS, filename

KEYS = {
    "customers": ["customer_id"],
    "sellers": ["seller_id"],
    "products": ["product_id"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "order_reviews": ["review_id", "order_id"],
    "translation": ["product_category_name"],
}
INTEGER = set(
    "order_item_id payment_sequential payment_installments review_score product_name_lenght product_description_lenght product_photos_qty product_weight_g product_length_cm product_height_cm product_width_cm".split()
)
MONEY = {"payment_value", "price", "freight_value"}
COORDINATES = {"geolocation_lat", "geolocation_lng"}
OPTIONAL = {
    "orders": {
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
    },
    "products": set(HEADERS["products"].split()[1:]),
    "order_reviews": {"review_comment_title", "review_comment_message"},
}
# Load parents before their foreign keys.
ORDER = [
    "customers",
    "sellers",
    "products",
    "translation",
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
    "geolocation",
]


def paths_for(raw: Path, source: str) -> dict[str, Path]:
    """Fail closed if a file is absent or synthetic input is mislabelled."""
    paths = {name: raw / filename(name) for name in ORDER}
    missing = [p.name for p in paths.values() if not p.is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing files in {raw}: {', '.join(missing)}. Extract all nine CSVs from {KAGGLE} or explicitly use --demo."
        )
    if (raw / ".supplychainiq-demo").exists() != (source == "demo"):
        raise ValueError(
            "Source label disagrees with demo marker. Keep data/raw separate from data/simulated/demo."
        )
    return paths


def read_raw(name: str, path: Path) -> pd.DataFrame:
    """Check names AND order, since COPY maps CSV fields positionally."""
    frame = pd.read_csv(
        path, encoding="utf-8-sig", dtype="string", keep_default_na=False, na_values=[""]
    )
    if (
        list(frame.columns) != HEADERS[name].split()
        or frame.empty
        or not isinstance(frame.index, pd.RangeIndex)
    ):
        raise ValueError(
            f"{path.name}: expected a non-empty CSV with header {HEADERS[name]}. Found {list(frame.columns)}"
        )
    return frame


def clean(name: str, raw: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicates. Reject ambiguous identities, bad measures and broken dates."""
    frame = raw.drop_duplicates().copy()
    for col in frame:
        v = frame[col]
        if col.endswith(("_id", "_state", "_city", "_prefix")) or col in {
            "order_status",
            "product_category_name",
        }:
            v = v.str.strip().replace("", pd.NA)
        if col not in OPTIONAL.get(name, set()) and v.isna().any():
            raise ValueError(f"{name}.{col}: required field is missing")
        if col in INTEGER | MONEY | COORDINATES:
            v = pd.to_numeric(v, errors="raise")
            if not np.isfinite(v.dropna()).all() or (col not in COORDINATES and (v < 0).any()):
                raise ValueError(f"{name}.{col}: invalid numeric value")
            if col in INTEGER:
                if ((v % 1) != 0).any():
                    raise ValueError(f"{name}.{col}: expected whole numbers")
                v = v.astype("Int64")
            if (
                col in MONEY
                and not np.isclose(
                    v.astype(float) * 100, np.round(v.astype(float) * 100), rtol=0, atol=1e-7
                ).all()
            ):
                raise ValueError(f"{name}.{col}: expected BRL cents")
        elif col.endswith(("_timestamp", "_date", "_at")):
            v = pd.to_datetime(v, format="%Y-%m-%d %H:%M:%S", errors="raise")
            if col not in OPTIONAL.get(name, set()) and v.isna().any():
                raise ValueError(f"{name}.{col}: invalid timestamp")
        elif col.endswith("_prefix"):
            if not v.str.fullmatch(r"[0-9]{1,5}").all():
                raise ValueError(f"{name}.{col}: invalid postal prefix")
            v = v.str.zfill(5)
        elif col.endswith("_state"):
            v = v.str.upper()
        elif col == "order_status":
            v = v.str.lower()
        frame[col] = v
    if name in KEYS and frame.duplicated(KEYS[name]).any():
        raise ValueError(f"{name}: conflicting duplicate key {KEYS[name]}")
    if name == "orders":
        if (frame.order_delivered_customer_date < frame.order_purchase_timestamp).any():
            raise ValueError("Delivery precedes purchase")
        if not frame.order_status.isin(
            "approved canceled created delivered invoiced processing shipped unavailable".split()
        ).all():
            raise ValueError("Unrecognised order status")
    if name == "order_reviews" and not frame.review_score.between(1, 5).all():
        raise ValueError("Review score outside 1 to 5")
    if (
        name == "geolocation"
        and ((frame.geolocation_lat.abs() > 90) | (frame.geolocation_lng.abs() > 180)).any()
    ):
        raise ValueError("Coordinate outside geographic range")
    if name == "order_items" and (frame.order_item_id < 1).any():
        raise ValueError("Order item sequence must start at one or higher")
    return frame


def stage(paths: dict[str, Path], destination: Path) -> dict[str, Any]:
    """Write validated Silver files one table at a time and record a quality profile."""
    destination.mkdir(parents=True, exist_ok=True)
    profiles = {}
    parent_ids = {}
    for name in ORDER:
        path = paths[name]
        raw = read_raw(name, path)
        df = clean(name, raw)
        refs = {
            "orders": ["customer_id"],
            "order_items": ["order_id", "product_id", "seller_id"],
            "order_reviews": ["order_id"],
            "order_payments": ["order_id"],
        }
        for key in refs.get(name, []):
            bad = ~df[key].isin(parent_ids[key])
            if bad.any():
                raise ValueError(f"{name}: {bad.sum()} orphan {key} references")
        if name in ("customers", "products", "sellers", "orders"):
            key = KEYS[name][0]
            parent_ids[key] = pd.Index(df[key])
        extra = {}
        if name == "products":
            product_categories = df.product_category_name.dropna()
        if name == "translation":
            extra["products_without_translation"] = int(
                (~product_categories.isin(df.product_category_name)).sum()
            )
        if name == "orders":
            extra["carrier_after_customer"] = int(
                (df.order_delivered_carrier_date > df.order_delivered_customer_date).sum()
            )
            sold = df.loc[df.order_status == "delivered"]
            if sold.empty:
                raise ValueError("No delivered orders in input")
            delivered_ids = pd.Index(sold.order_id)
            extra["missing_delivery_timestamps"] = int(
                sold.order_delivered_customer_date.isna().sum()
            )
            extra["delivered_orders"] = len(sold)
            extra["last_delivered_purchase"] = str(sold.order_purchase_timestamp.max().date())
        if name == "order_items" and not delivered_ids.isin(df.order_id).all():
            raise ValueError("Delivered order missing all items")
        if name == "order_items":
            extra["orders_without_lines"] = int((~parent_ids["order_id"].isin(df.order_id)).sum())
        if name == "geolocation":
            extra["outside_brazil_screen"] = int(
                (~df.geolocation_lat.between(-34, 6) | ~df.geolocation_lng.between(-74, -34)).sum()
            )
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        profiles[name] = {
            "file": path.name,
            "sha256": digest,
            "raw": len(raw),
            "silver": len(df),
            "duplicates": len(raw) - len(df),
            "nulls": raw.isna().sum().to_dict(),
            "types": df.dtypes.astype(str).to_dict(),
            **extra,
        }
        df.to_csv(destination / f"{name}.csv", index=False, date_format="%Y-%m-%d %H:%M:%S")
        logging.info("%s: %d raw -> %d validated", name, len(raw), len(df))
        del df, raw
    return profiles
