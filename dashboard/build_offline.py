"""Capture live FastAPI responses to a single, self-contained, read-only HTML file."""

import argparse
import base64
import json
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi.testclient import TestClient

from api.main import WEB, app

PAGE_SIZE = 12


def capture(client: TestClient) -> dict:
    """Save aggregates, first ranking pages and matching product forecasts from one run."""
    snapshot = {}
    products = set()
    metadata = None

    def save(path: str, **params: str | int) -> None:
        nonlocal metadata
        url = f"{path}?{urlencode(params)}"
        response = client.get(url)
        response.raise_for_status()
        data = response.json()
        if metadata is not None and data["meta"] != metadata:
            raise RuntimeError("The pipeline published a new run during capture. Retry.")
        metadata = data["meta"]
        if "sales-trends" in path or "suppliers" in path:
            if len(data["items"]) != data["total"]:
                raise RuntimeError("Increase the capture limit for this dataset.")
        products.update(row["product_id"] for row in data.get("items", []) if "product_id" in row)
        snapshot[url] = data

    save("/analytics/overview")
    save("/analytics/sales-trends", limit=200)
    save("/suppliers/performance", limit=200)
    for sort in ["top", "slow", "revenue"]:
        save("/analytics/product-performance", sort=sort, limit=PAGE_SIZE, offset=0, q="")
    save("/inventory/recommendations", limit=PAGE_SIZE, offset=0, q="")
    save("/inventory/status", limit=PAGE_SIZE, offset=0, q="")
    for status in ["critical", "reorder_soon", "healthy", "excess", "insufficient_data"]:
        save("/inventory/status", limit=PAGE_SIZE, offset=0, q="", status=status)
    for product_id in sorted(products):
        save(f"/forecast/{quote(product_id, safe='')}")
    return snapshot


def build(destination: Path) -> None:
    """Inline styles, mark, code and safe JSON. The resulting page needs no server."""
    with TestClient(app) as client:
        snapshot = capture(client)
    output = (WEB / "index.html").read_text(encoding="utf-8")
    mark = base64.b64encode((WEB / "mark.svg").read_bytes()).decode()
    output = output.replace("/assets/mark.svg", "data:image/svg+xml;base64," + mark)
    css = (WEB / "style.css").read_text(encoding="utf-8")
    output = output.replace(
        '<link rel="stylesheet" href="/assets/style.css">', f"<style>{css}</style>"
    )
    output = output.replace('  <script defer src="/assets/app.js"></script>', "")
    # Never allow category names or other source values to close the script element.
    payload = json.dumps(snapshot, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    script = (WEB / "app.js").read_text(encoding="utf-8")
    bundle = f"<script>window.SUPPLYCHAIN_SNAPSHOT={payload};</script>\n<script>{script}</script>"
    output = output.replace("</body>", bundle + "\n</body>")
    destination.parent.mkdir(exist_ok=True, parents=True)
    destination.write_text(output, encoding="utf-8")
    print(f"Captured {len(snapshot)} API responses in {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Output HTML file")
    build(parser.parse_args().destination)
