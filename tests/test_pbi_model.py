"""Check the Power BI project against its Power Query, DAX and warehouse sources."""

import json
import re
from pathlib import Path

import pytest

from src.db import connect

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard"
PROJECT = DASHBOARD / "powerbi" / "SupplyChainIQ.SemanticModel"
MODEL = json.loads((PROJECT / "model.bim").read_text(encoding="utf-8"))["model"]
TABLES = {t["name"]: t for t in MODEL["tables"]}
COLUMNS = {name: {c["name"]: c for c in t["columns"]} for name, t in TABLES.items()}


def test_pbi_imports_and_types():
    assert json.loads((PROJECT / "definition.pbism").read_text())["version"] == "4.0"
    expressions = {e["name"]: e["expression"] for e in MODEL["expressions"]}
    assert "IsParameterQuery=true" in expressions["GoldFolder"]
    query = (DASHBOARD / "Gold.pq").read_text(encoding="utf-8").strip()
    assert "\n".join(expressions["Gold"]) == query
    groups = {
        name: re.findall(r'"([^"]+)"', items)
        for name, items in re.findall(r"(\w+)\s*=\s*\{([^}]*)\}", query)
    }
    assert set(groups["allowed"]) == TABLES.keys()
    types = {
        "dateFields": "dateTime",
        "integers": "int64",
        "decimals": "double",
        "currency": "decimal",
        "booleans": "boolean",
    }
    expected = {field: kind for group, kind in types.items() for field in groups[group]}
    for table, spec in TABLES.items():
        (partition,) = spec["partitions"]
        assert partition["mode"] == "import" and partition["source"]["type"] == "m"
        assert f'Gold("{table}")' in "\n".join(partition["source"]["expression"])
        for col in spec["columns"]:
            assert col["dataType"] == expected.get(col["sourceColumn"], "string")


def test_pbi_dax_matches_source_and_resolves():
    dax = (DASHBOARD / "measures.dax").read_text(encoding="utf-8")
    blocks = re.split(r"\n\s*\n", re.sub(r"(?m)^//.*\n", "", dax).strip())
    expected = dict(block.split(" =\n", 1) for block in blocks)
    measures = {m["name"]: "\n".join(m["expression"]) for m in TABLES["run_info"]["measures"]}
    assert measures == expected
    for expr in measures.values():
        for table, field in re.findall(r"(\w*)\[([^]]+)\]", expr):
            assert field in (COLUMNS[table] if table else measures)


def test_pbi_links_and_calendar():
    assert TABLES["dim_date"]["dataCategory"] == "Time"
    assert COLUMNS["dim_date"]["calendar_date"]["isKey"]
    links = MODEL["relationships"]
    assert len({(r["fromTable"], r["fromColumn"]) for r in links}) == len(links) == 22
    for rel in links:
        assert rel["isActive"] and rel["crossFilteringBehavior"] == "oneDirection"
        assert (rel["fromCardinality"], rel["toCardinality"]) == ("many", "one")
        assert rel["toTable"].startswith("dim_")
        assert rel["fromTable"].startswith("fact_") or rel["fromTable"] == "dim_product"
        foreign = COLUMNS[rel["fromTable"]][rel["fromColumn"]]
        primary = COLUMNS[rel["toTable"]][rel["toColumn"]]
        assert primary["isKey"] and primary["dataType"] == foreign["dataType"]


@pytest.mark.integration
def test_pbi_inputs_match_gold(warehouse):
    with connect(warehouse) as conn:
        columns = conn.execute("""
            SELECT table_name, column_name FROM information_schema.columns
            WHERE table_schema = 'gold' AND table_name IN (
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'gold' AND table_type = 'BASE TABLE'
            )
        """).fetchall()
    imported = {
        (table, col["sourceColumn"]) for table, spec in TABLES.items() for col in spec["columns"]
    }
    # Power Query adds this slicer label after reading the Gold files.
    imported.remove(("dim_product", "Focus product"))
    assert imported == {(c["table_name"], c["column_name"]) for c in columns}
