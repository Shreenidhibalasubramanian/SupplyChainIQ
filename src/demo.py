"""Small, deterministic synthetic Olist-format exports for offline tests and demos."""

import csv
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from random import Random

from src.contract import HEADERS, filename

CATEGORIES = [
    ("esporte_lazer", "sports_leisure"),
    ("brinquedos", "toys"),
    ("relogios_presentes", "watches_gifts"),
    ("livros_interesse_geral", "books_general_interest"),
]
LOCATIONS = [
    ("01001", "sao paulo", "SP", -23.55, -46.63),
    ("20010", "rio de janeiro", "RJ", -22.91, -43.17),
    ("30110", "belo horizonte", "MG", -19.92, -43.94),
    ("80010", "curitiba", "PR", -25.43, -49.27),
]
MARKER = "SupplyChainIQ synthetic demo v1\n"


def generate_demo(directory: Path) -> None:
    """Create nine simulated CSVs, refusing to replace unmarked source exports."""
    directory.mkdir(parents=True, exist_ok=True)
    marker = directory / ".supplychainiq-demo"
    targets = {name: directory / filename(name) for name in HEADERS}
    if marker.is_symlink() or any(path.is_symlink() for path in targets.values()):
        raise ValueError("Demo destinations cannot be symbolic links")
    if marker.exists():
        if marker.read_text(encoding="utf-8") != MARKER:
            raise ValueError("Unrecognised demo directory marker")
    elif any(path.exists() for path in targets.values()):
        raise ValueError("Refusing to overwrite existing CSV files outside a marked demo directory")
    else:
        marker.write_text(MARKER, encoding="utf-8")

    rng = Random(42)
    rows = defaultdict(list)
    rows["translation"].extend(CATEGORIES)
    for i, (prefix, city, state, lat, lng) in enumerate(LOCATIONS, 1):
        rows["sellers"].append((f"SELLER-{i:03}", prefix, city, state))
        # Two observations per ZIP exercise the many-to-one geolocation rollup.
        for offset in (0, 0.001):
            rows["geolocation"].append((prefix, lat + offset, lng + offset, city, state))
    for n in range(1, 15):
        category = CATEGORIES[(n - 1) % len(CATEGORIES)][0]
        rows["products"].append(
            (f"SKU-{n:03}", category, 18 + n, 80 + 10 * n, 2, 100 + 50 * n, 24, 8, 15)
        )

    for day in range(150):
        stamp = datetime(2018, 4, 2) + timedelta(days=day)
        # Weekend lift, small growth trend, a new product and one never ordered.
        order_count = 3 + rng.randrange(4) + 2 * (stamp.weekday() >= 5) + day // 75
        for _ in range(order_count):
            n = len(rows["orders"]) + 1
            order_id = f"DEMO-{n:05}"
            customer = f"CUST-{n:05}"
            person = rng.randrange(500)
            location = LOCATIONS[person % len(LOCATIONS)]
            rows["customers"].append((customer, f"PERSON-{person:04}", *location[:3]))
            purchased = stamp + timedelta(hours=rng.randrange(8, 20), minutes=rng.randrange(60))
            canceled = n == 9
            receipt = purchased + timedelta(days=rng.randint(3, 10))
            rows["orders"].append(
                (
                    order_id,
                    customer,
                    "canceled" if canceled else "delivered",
                    purchased,
                    purchased + timedelta(minutes=10),
                    None if canceled else purchased + timedelta(days=1),
                    None if canceled else receipt,
                    stamp + timedelta(days=8),
                )
            )
            total_cents = 0
            for line in range(1, 2 + int(n % 4 == 0) + int(n % 15 == 0)):
                product = rng.choices(range(1, 13), weights=range(12, 0, -1))[0]
                if day >= 145 and line == 1 and n % 3 == 0:
                    product = 13
                price = 999 + 375 * product
                freight = 500 + 50 * (person % len(LOCATIONS))
                total_cents += price + freight
                rows["order_items"].append(
                    (
                        order_id,
                        line,
                        f"SKU-{product:03}",
                        f"SELLER-{1 + product % 4:03}",
                        purchased + timedelta(days=3),
                        f"{price / 100:.2f}",
                        f"{freight / 100:.2f}",
                    )
                )
            voucher = 500 if n % 11 == 0 else 0
            rows["order_payments"].append(
                (order_id, 1, "credit_card", 1, f"{(total_cents - voucher) / 100:.2f}")
            )
            if voucher:
                rows["order_payments"].append((order_id, 2, "voucher", 1, "5.00"))
            if not canceled and n % 5:
                rows["order_reviews"].append(
                    (
                        f"REVIEW-{n:05}",
                        order_id,
                        3 if (receipt - purchased).days > 8 else 5,
                        None,
                        "Demo, received" if n % 3 == 0 else None,
                        receipt + timedelta(days=1),
                        receipt + timedelta(days=2),
                    )
                )

    for name, path in targets.items():
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(HEADERS[name].split())
            writer.writerows(rows[name])
