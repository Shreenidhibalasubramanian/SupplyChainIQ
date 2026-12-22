"""Validate PBIP and PBIR contracts with Microsoft's published schemas.

Run with `python tests/validate_pbir.py` and jsonschema>=4.22,<5 installed.
This is an opt-in network check, separate from the offline test suite.
"""

import json
import re
from functools import cache
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from jsonschema.validators import validator_for
from referencing import Registry, Resource

PROJECT = Path(__file__).resolve().parents[1] / "dashboard/powerbi"
REPORT = PROJECT / "SupplyChainIQ.Report"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric/"
GITHUB = "https://raw.githubusercontent.com/microsoft/json-schemas/main/fabric/"


@cache
def retrieve(uri):
    """Fetch only official Fabric schemas, including their relative references."""
    path = uri.removeprefix(SCHEMAS)
    if path == uri or not re.fullmatch(
        r"(?:[A-Za-z0-9]+/)+\d+\.\d+\.\d+/schema(?:[.-]embedded)?\.json", path
    ):
        raise ValueError(f"Unexpected schema URL {uri!r}")
    # Some Microsoft embedded schema IDs use a dot in place of the file's hyphen.
    path = path.replace("schema.embedded.json", "schema-embedded.json")
    for base in (GITHUB, SCHEMAS):
        try:
            with urlopen(base + path, timeout=25) as response:
                return Resource.from_contents(json.load(response))
        except (URLError, TimeoutError, ValueError):
            if base == SCHEMAS:
                raise


def main():
    registry = Registry(retrieve=retrieve)
    files = [
        PROJECT / "SupplyChainIQ.pbip",
        PROJECT / "SupplyChainIQ.SemanticModel/definition.pbism",
        REPORT / "definition.pbir",
        *sorted((REPORT / "definition").rglob("*.json")),
    ]
    for path in files:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
        try:
            schema = retrieve(document["$schema"]).contents
            validator_for(schema)(schema, registry=registry).validate(document)
        except Exception as exc:
            raise RuntimeError(f"Cannot validate {path.relative_to(PROJECT)}") from exc
    print(f"Validated {len(files)} Power BI project files against Microsoft schemas.")


if __name__ == "__main__":
    main()
