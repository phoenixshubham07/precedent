"""PostgreSQL backend and row-level security.

Runs only when PRECEDENT_TEST_ADMIN_URL points at a PostgreSQL server with pgvector
(the Compose `postgres` service locally, a service container in CI). The tests create
and use a separate `precedent_test` database.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit, urlunsplit

import pytest

ADMIN = os.environ.get("PRECEDENT_TEST_ADMIN_URL")
pytestmark = pytest.mark.skipif(not ADMIN, reason="PRECEDENT_TEST_ADMIN_URL not set")

TEST_DB = "precedent_test"
APP_PASSWORD = "app-test-password"
# Roles are cluster-wide: the tests use their own role so they never change the password of
# the role a running stack on the same server uses.
TEST_APP_ROLE = "precedent_app_test"


def _with(url: str, *, user: str | None = None, password: str | None = None, db: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or "localhost"
    port = f":{parts.port}" if parts.port else ""
    auth = f"{user or parts.username}:{password or parts.password}@"
    return urlunsplit((parts.scheme, f"{auth}{host}{port}", f"/{db}", "", ""))


@pytest.fixture(scope="module")
def urls(real):

    from precedent import db

    assert ADMIN
    with db.connect(ADMIN, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {TEST_DB}")
    admin = _with(ADMIN, db=TEST_DB)
    db.setup(admin, APP_PASSWORD, TEST_APP_ROLE)
    _, corpus, ledger = real
    db.ingest(admin, corpus, ledger)
    return admin, _with(ADMIN, user=TEST_APP_ROLE, password=APP_PASSWORD, db=TEST_DB)


@pytest.fixture(scope="module")
def app_conn(urls):
    from precedent import db

    with db.connect(urls[1]) as conn:
        yield conn


def test_no_role_set_means_no_rows(app_conn):
    from precedent import db

    assert db.row_counts_as(app_conn, None) == {"records": 0, "claims": 0}


@pytest.mark.parametrize(
    ("role", "records"),
    [("External", 0), ("Staff", 670 - 134), ("Manager", 670)],
)
def test_rows_visible_per_role(app_conn, role, records):
    from precedent import db

    assert db.row_counts_as(app_conn, role)["records"] == records


def test_staff_cannot_select_restricted_rows_even_by_id(app_conn):
    from precedent import db

    with app_conn.transaction():
        db._scoped(app_conn, "Staff")
        rows = app_conn.execute(
            "SELECT record_id FROM records WHERE visibility = 'Restricted' OR record_id = 'D023'"
        ).fetchall()
    assert rows == []


def test_app_role_is_read_only(app_conn):
    import psycopg

    with pytest.raises(psycopg.errors.InsufficientPrivilege), app_conn.transaction():
        app_conn.execute("UPDATE records SET body = 'x'")


def test_role_setting_does_not_outlive_the_transaction(app_conn):
    from precedent import db

    db.row_counts_as(app_conn, "Manager")
    assert db.row_counts_as(app_conn, None)["records"] == 0


def test_postgres_backend_matches_in_memory_on_full_suite(urls, real):
    from precedent.backend import PostgresBackend
    from precedent.benchmark import evaluate_suite, synthesize_suite

    _, corpus, _ = real
    backend = PostgresBackend(urls[1])
    try:
        suite = synthesize_suite(corpus)
        for role in ("External", "Staff", "Manager"):
            view_corpus, view_ledger = backend.view(role)
            part = [e for e in suite if e.role == role]
            report = evaluate_suite(view_corpus, view_ledger, part)
            assert report.failures == [], role
        staff_corpus, _ = backend.view("Staff")
        assert all(r.visibility == "Internal" for r in staff_corpus.records.values())
    finally:
        backend.close()


def test_backend_cache_refreshes_after_reingest(urls, real):
    from precedent import db
    from precedent.backend import PostgresBackend

    backend = PostgresBackend(urls[1])
    try:
        first, _ = backend.view("Staff")
        assert backend.view("Staff")[0] is first  # cached
        _, corpus, ledger = real
        db.ingest(urls[0], corpus, ledger)
        assert backend.view("Staff")[0] is not first  # new data version
    finally:
        backend.close()
