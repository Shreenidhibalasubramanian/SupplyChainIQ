#!/usr/bin/env bash
# For an isolated, disposable PostgreSQL service on the CI job network.
set -euo pipefail

python -m pip install -r requirements.txt
python -m pip check
python -m ruff check .
python -m ruff format --check .

python - <<'PY'
import os, psycopg
with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as db:
    print(db.execute("SELECT version()").fetchone()[0])
    assert db.info.server_version // 10000 == 16
    assert db.info.dbname == "supplychainiq_test"
PY

python -m pytest -q --junitxml=/tmp/results.xml
python - <<'PY'
import xml.etree.ElementTree as ET
report = ET.parse("/tmp/results.xml")
assert not report.findall(".//skipped"), "A test was skipped"
PY

DATABASE_URL="$TEST_DATABASE_URL" python -m scripts.verify
