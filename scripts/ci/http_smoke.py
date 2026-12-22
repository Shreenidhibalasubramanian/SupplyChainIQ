"""Reconcile all published demo endpoints with the in-container SQL and API results."""

import json
import os
import urllib.request
from pathlib import Path

proof = json.loads((Path(os.environ["RUNNER_TEMP"]) / "verification.json").read_text())
assert proof["engine"].startswith("PostgreSQL 16.")
assert proof["overview"]["orders"] == 844 and proof["gold"]["fact_order_items"] == 1111
assert all(proof["checks"].values())
base = "http://127.0.0.1:8000"
with urllib.request.urlopen(base + "/openapi.json", timeout=10) as response:
    paths = set(json.load(response)["paths"])
for endpoint in proof["requests"]:
    with urllib.request.urlopen(base + endpoint, timeout=10) as response:
        print(response.status, endpoint)
        assert response.status == 200
        path = "/forecast/{product_id}" if endpoint.startswith("/forecast/") else endpoint
        if path in paths:
            data = json.load(response)
            assert data["meta"]["source"] == "demo"
            if path == "/health":
                assert data["database"] == "connected"
            if path == "/analytics/overview":
                assert data["orders"] == 844 and data["units"] == 1111
            paths.remove(path)
assert not paths, f"Untested API endpoints: {paths}"
