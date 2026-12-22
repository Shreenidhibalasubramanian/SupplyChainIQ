"""Use a disposable warehouse only, never the active DATABASE_URL."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from psycopg.conninfo import conninfo_to_dict

from src.pipeline import run


@pytest.fixture(scope="session")
def warehouse(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip(
            "Set TEST_DATABASE_URL to a disposable database ending in _test to run integration tests"
        )
    if dsn == "pglite://test":
        dsn = "pglite://" + str(tmp_path_factory.mktemp("embedded"))
    elif not conninfo_to_dict(dsn).get("dbname", "").endswith("_test"):
        pytest.fail("Use a dedicated TEST_DATABASE_URL with a database ending in _test")
    directory: Path = tmp_path_factory.mktemp("data")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", dsn)
        run(directory, demo=True, dsn=dsn)
        yield dsn
