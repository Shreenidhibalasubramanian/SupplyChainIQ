"""Common PostgreSQL sessions. psycopg is the normal network driver."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row


@contextmanager
def connect(dsn: str, **kwargs: Any) -> Iterator[Any]:
    """Start one transaction. Explicit pglite paths opt into local verification."""
    kwargs.setdefault("row_factory", dict_row)
    if dsn.startswith("pglite://"):
        from src.embedded import session

        with session(dsn) as conn:
            yield conn
    else:
        with psycopg.connect(dsn, **kwargs) as conn:
            yield conn


def transfer(conn: Any, statement: str, path: Path, *, export: bool = False) -> None:
    """Stream PostgreSQL CSV in bounded chunks in either direction."""
    if hasattr(conn, "transfer"):
        conn.transfer(statement, path, export)
        return
    with conn.cursor() as cur, cur.copy(statement) as stream:
        if export:
            with path.open("wb") as file:
                for block in stream:
                    file.write(block)
        else:
            with path.open("rb") as file:
                while block := file.read(1 << 20):
                    stream.write(block)
