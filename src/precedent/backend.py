"""Where records come from: the workbook in memory, or PostgreSQL under row-level security.

Every surface (API, CLI, MCP) asks a backend for `view(role)` and gets a corpus and ledger
for that role. With PostgreSQL, the corpus contains only rows the database returned for
the role, so the ledger's own access checks are a second, independent layer.
"""

from __future__ import annotations

import os
import threading
from typing import Protocol

from precedent.corpus import Corpus
from precedent.data import load_dataset
from precedent.ledger import Ledger

DATABASE_URL_ENV = "PRECEDENT_DATABASE_URL"
CONNECT_TIMEOUT_S = 5


class Backend(Protocol):
    name: str

    def view(self, role: str) -> tuple[Corpus, Ledger]: ...

    def health(self) -> dict[str, object]: ...


class InMemoryBackend:
    name = "workbook"

    def __init__(self, dataset: str | None = None) -> None:
        self.dataset = load_dataset(dataset)
        self.corpus = Corpus.from_dataset(self.dataset)
        self.ledger = Ledger(self.corpus)

    def view(self, role: str) -> tuple[Corpus, Ledger]:
        self.corpus.policy.role(role)  # validate
        return self.corpus, self.ledger

    def health(self) -> dict[str, object]:
        return {"backend": self.name, "dataset": self.dataset.summary()}


class PostgresBackend:
    name = "postgres"

    def __init__(self, url: str) -> None:
        from psycopg_pool import ConnectionPool

        self.pool = ConnectionPool(
            url,
            min_size=1,
            max_size=4,
            open=True,
            timeout=10,
            kwargs={"connect_timeout": CONNECT_TIMEOUT_S},
        )
        self._cache: dict[str, tuple[str | None, Corpus, Ledger]] = {}
        self._lock = threading.Lock()

    def view(self, role: str) -> tuple[Corpus, Ledger]:
        from precedent import db

        with self.pool.connection() as conn:
            version = db.data_version(conn)
            key = role.strip().casefold()
            with self._lock:
                hit = self._cache.get(key)
            if hit and hit[0] == version:
                return hit[1], hit[2]
            corpus, ledger = db.load_view(conn, role)
        with self._lock:
            self._cache[key] = (version, corpus, ledger)
        return corpus, ledger

    def health(self) -> dict[str, object]:
        from precedent import db

        with self.pool.connection() as conn:
            return {
                "backend": self.name,
                "data_version": db.data_version(conn),
                "rows_visible_without_role": db.row_counts_as(conn, None),
            }

    def close(self) -> None:
        self.pool.close()


def from_env(dataset: str | None = None) -> Backend:
    url = os.environ.get(DATABASE_URL_ENV)
    return PostgresBackend(url) if url else InMemoryBackend(dataset)
