"""Offline checks for Power BI page layout, interactions and semantic bindings."""

import json
import re
from itertools import combinations
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1] / "dashboard/powerbi"
REPORT = PROJECT / "SupplyChainIQ.Report"
MODEL = PROJECT / "SupplyChainIQ.SemanticModel"
PAGES = REPORT / "definition/pages"
TITLES = [
    "Executive Overview",
    "Product Analytics",
    "Demand Forecast",
    "Inventory Intelligence",
    "Supplier Performance",
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def visuals(page):
    return {f.parent.name: read(f) for f in (PAGES / page / "visuals").glob("*/visual.json")}


def objects(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from objects(child)


ORDER = read(PAGES / "pages.json")["pageOrder"]
TABLES = {table["name"]: table for table in read(MODEL / "model.bim")["model"]["tables"]}


def test_project_links_and_order():
    pbip = read(PROJECT / "SupplyChainIQ.pbip")
    assert PROJECT / pbip["artifacts"][0]["report"]["path"] == REPORT
    link = read(REPORT / "definition.pbir")["datasetReference"]["byPath"]
    assert (REPORT / link["path"]).resolve() == MODEL
    theme = read(REPORT / "definition/report.json")["themeCollection"]["customTheme"]
    assert read(REPORT / "StaticResources" / theme["type"] / theme["name"]) == read(
        PROJECT.parent / "theme.json"
    )
    assert read(PAGES / "pages.json")["activePageName"] == ORDER[0]
    assert set(ORDER) == {p.parent.name for p in PAGES.glob("*/page.json")}
    assert [read(PAGES / p / "page.json")["displayName"] for p in ORDER] == TITLES


@pytest.mark.parametrize("page_id", ORDER, ids=TITLES)
def test_layout_and_interactions(page_id):
    page = read(PAGES / page_id / "page.json")
    assert page["name"] == page_id and re.fullmatch(r"[a-f0-9]{20}", page_id)
    visual_map = visuals(page_id)
    types = [v["visual"]["visualType"] for v in visual_map.values()]
    assert types.count("card") == 5 and types.count("pageNavigator") == 1
    assert types.count("slicer") >= 2
    positions = [v["position"] for v in visual_map.values()]
    assert len({p["tabOrder"] for p in positions}) == len(positions)
    for p in positions:
        assert 24 <= p["x"] < p["x"] + p["width"] <= page["width"] - 24
        assert 24 <= p["y"] < p["y"] + p["height"] <= page["height"] - 24
    for a, b in combinations(positions, 2):
        assert (
            a["x"] + a["width"] <= b["x"]
            or b["x"] + b["width"] <= a["x"]
            or a["y"] + a["height"] <= b["y"]
            or b["y"] + b["height"] <= a["y"]
        )
    for interaction in page.get("visualInteractions", []):
        assert interaction["source"] in visual_map and interaction["target"] in visual_map
        assert interaction["type"] == "NoFilter"


@pytest.mark.parametrize("page_id", ORDER, ids=TITLES)
def test_fields_and_roles(page_id):
    for visual_id, spec in visuals(page_id).items():
        assert spec["name"] == visual_id and re.fullmatch(r"[a-f0-9]{20}", visual_id)
        visual = spec["visual"]
        roles = visual.get("query", {}).get("queryState", {})
        if visual["visualType"] in {"card", "slicer", "tableEx"}:
            assert set(roles) == {"Values"}
        elif visual["visualType"] != "pageNavigator":
            assert {"Category", "Y"} <= roles.keys()
        refs = {p["queryRef"] for r in roles.values() for p in r["projections"]}
        for ordering in visual.get("query", {}).get("sortDefinition", {}).get("sort", []):
            (field,) = ordering["field"].values()
            assert field["Expression"]["SourceRef"]["Entity"] + "." + field["Property"] in refs
        # The filter's SourceRef names its From alias. Projections use entity names.
        aliases = {f["Name"]: f["Entity"] for o in objects(spec) for f in o.get("From", [])}
        for item in objects(spec):
            for kind, members in (("Measure", "measures"), ("Column", "columns")):
                if kind in item:
                    field = item[kind]
                    source = field["Expression"]["SourceRef"]
                    table = source.get("Entity") or aliases[source["Source"]]
                    assert field["Property"] in {f["name"] for f in TABLES[table][members]}


def test_forecast_selection_and_cohort_scope():
    page = read(PAGES / ORDER[2] / "page.json")
    specs = visuals(ORDER[2])
    (comparison,) = (i for i, v in specs.items() if v["visual"]["visualType"] == "tableEx")
    ignored = {(x["source"], x["target"]) for x in page["visualInteractions"]}
    selections = {}
    for visual_id, item in specs.items():
        visual = item["visual"]
        if visual["visualType"] != "slicer":
            continue
        props = visual["objects"]["general"][0]["properties"]
        condition = props["filter"]["filter"]["Where"][0]["Condition"]["In"]
        name = condition["Expressions"][0]["Column"]["Property"]
        selections[name] = condition["Values"][0][0]["Literal"]["Value"]
        if name in {"split", "model"}:
            assert (visual_id, comparison) in ignored
    assert selections == {
        "Focus product": "'Featured SKU'",
        "split": "'test'",
        "model": "'moving_average'",
    }
