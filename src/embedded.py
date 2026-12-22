"""Optional single-process PostgreSQL checks via Node and PGlite. No production traffic."""

import atexit
import json
import re
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

import psycopg

from src.config import ROOT

_lock = Lock()


class Rows:
    """Small SELECT results only. The ETL uses COPY to transfer large tables."""

    def __init__(self, rows: list[dict]):
        self.rows = rows

    def fetchone(self) -> dict | None:
        return next(iter(self.rows), None)

    def fetchall(self) -> list[dict]:
        return self.rows


class Engine:
    """A single embedded engine owned exclusively by the current Python process."""

    def __init__(self, directory: str):
        path = Path(directory).resolve()
        path.mkdir(parents=True, exist_ok=True)
        self.process = subprocess.Popen(
            ["node", str(ROOT / "scripts/embedded.mjs"), str(path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )

    def request(self, **payload: Any) -> Rows:
        self.process.stdin.write(json.dumps(payload, default=str) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise psycopg.OperationalError(
                "Embedded PostgreSQL stopped. Check Node and npm install."
            )
        result = json.loads(line)
        if "error" in result:
            raise psycopg.ProgrammingError(str(result))
        return Rows(result["rows"])

    def execute(self, query: Any, params: Any = ()) -> Rows:
        """Map psycopg placeholders to PostgreSQL parameters, keeping data separate."""
        sql = query if isinstance(query, str) else query.as_string()
        keys: list[str] = []
        values = []

        def substitute(match: re.Match) -> str:
            key = match.group(1)
            if key is not None and key in keys:
                return f"${keys.index(key) + 1}"
            values.append(params[key] if key is not None else params[len(values)])
            keys.append(key)
            return f"${len(values)}"

        sql = re.sub(r"%(?:\((\w+)\))?s", substitute, sql)
        return self.request(command="query", sql=sql, values=values)

    def transfer(self, statement: str, path: Path, export: bool) -> None:
        self.request(command="write" if export else "read", sql=statement, path=path.resolve())

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait(timeout=60)


_engines: dict[str, Engine] = {}


@atexit.register
def shutdown() -> None:
    for engine in _engines.values():
        engine.close()
    _engines.clear()


@contextmanager
def session(dsn: str) -> Iterator[Engine]:
    """Serialize requests. Use only one Python process per embedded data directory."""
    with _lock:
        if dsn not in _engines:
            _engines[dsn] = Engine(dsn.removeprefix("pglite://"))
        engine = _engines[dsn]
        engine.execute("BEGIN")
        try:
            yield engine
        except BaseException:
            engine.execute("ROLLBACK")
            raise
        else:
            engine.execute("COMMIT")
