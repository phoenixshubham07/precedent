"""PostgreSQL storage: schema setup, ingestion, and role-scoped reads under row-level security.

Two connection identities:

- admin (`PRECEDENT_ADMIN_DATABASE_URL`): creates the schema and the application role, and
  ingests data. Used only by `precedent db setup` / `precedent db ingest`.
- app (`PRECEDENT_DATABASE_URL`): the API's identity. SELECT only, never BYPASSRLS. Every
  read runs in a transaction that sets `precedent.viewer_role`, so the database itself
  returns only rows that role may read.

Threat model: row-level security protects against application bugs that would otherwise
leak data (a search query missing a filter, a model prompt built from the wrong rows). It
does not protect against a fully compromised API process, which could set any role.
"""

from __future__ import annotations

import uuid
from importlib import resources
from typing import Any

import psycopg
from psycopg import sql

from precedent.acts import Act, Extraction
from precedent.corpus import AccessPolicy, Corpus, Kind, Record
from precedent.ledger import Ledger

APP_ROLE = "precedent_app"
CONNECT_TIMEOUT_S = 5  # fail fast with a clear error instead of hanging on a dead host


def connect(url: str, **kwargs: Any) -> psycopg.Connection:
    return psycopg.connect(url, connect_timeout=CONNECT_TIMEOUT_S, **kwargs)


def schema_sql() -> str:
    return resources.files("precedent.db").joinpath("schema.sql").read_text(encoding="utf-8")


def setup(admin_url: str, app_password: str, app_role: str = APP_ROLE) -> None:
    """Create extension, tables, policies and the read-only application role. Idempotent.

    Roles are cluster-wide in PostgreSQL: use a distinct `app_role` per environment
    (tests use their own) so one environment never changes another's password."""
    with connect(admin_url, autocommit=True) as conn:
        conn.execute(schema_sql())
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [app_role]).fetchone()
        verb = "ALTER" if exists else "CREATE"
        conn.execute(
            sql.SQL(
                "{} ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}"
            ).format(sql.SQL(verb), sql.Identifier(app_role), sql.Literal(app_password))
        )
        db = conn.execute("SELECT current_database()").fetchone()[0]
        app = sql.Identifier(app_role)
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(db), app))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(app))
        conn.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(app))
        conn.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(app))
        conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION precedent_visible(text) TO {}").format(app))


def ingest(admin_url: str, corpus: Corpus, ledger: Ledger) -> str:
    """Replace all data in one transaction. Returns the new data version."""
    version = uuid.uuid4().hex
    with connect(admin_url) as conn, conn.transaction(), conn.cursor() as cur:
        cur.execute(
            "TRUNCATE claims, records, projects, people, access_rules, viewer_roles CASCADE"
        )
        cur.executemany(
            "INSERT INTO viewer_roles (role) VALUES (%s)", [(r,) for r in corpus.policy.allowed]
        )
        cur.executemany(
            "INSERT INTO access_rules (role, visibility) VALUES (%s, %s)",
            [(r, v) for r, levels in corpus.policy.allowed.items() for v in sorted(levels)],
        )
        cur.executemany(
            "INSERT INTO projects (project_id, name, levels) VALUES (%s, %s, %s)",
            [
                (pid, name, list(corpus.project_levels.get(pid, ())))
                for pid, name in sorted(corpus.projects.items())
            ],
        )
        cur.executemany(
            "INSERT INTO people (person_id, name, team, role) VALUES (%s, %s, %s, %s)",
            [
                (pid, str(p.get("name") or ""), p.get("team"), p.get("role"))
                for pid, p in sorted(corpus.people.items())
            ],
        )
        cur.executemany(
            """INSERT INTO records (record_id, kind, project_id, ts, author_id, visibility,
                   title, status, supersedes, channel, due_date, body, refs)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [
                (
                    r.record_id,
                    r.kind.value,
                    r.project_id,
                    r.timestamp,
                    r.author_id,
                    r.visibility,
                    r.title,
                    r.status,
                    r.supersedes,
                    r.channel,
                    r.due_date,
                    r.text,
                    list(r.refs),
                )
                for r in corpus.records.values()
            ],
        )
        cur.executemany(
            """INSERT INTO claims (record_id, project_id, visibility, act, attribute, value,
                   previous, reason, alternative, confidence, method)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [
                (
                    c.record.record_id,
                    c.record.project_id,
                    c.record.visibility,
                    c.extraction.act.value,
                    c.extraction.attribute,
                    c.extraction.value,
                    c.extraction.previous,
                    c.extraction.reason,
                    c.extraction.alternative,
                    c.extraction.confidence,
                    c.extraction.method,
                )
                for c in ledger.claims.values()
            ],
        )
        cur.execute(
            """INSERT INTO meta (key, value) VALUES ('data_version', %s)
               ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value""",
            [version],
        )
    return version


def _scoped(conn: psycopg.Connection, role: str) -> None:
    """Set the viewer role for the current transaction only."""
    conn.execute("SELECT set_config('precedent.viewer_role', %s, true)", [role])


def data_version(conn: psycopg.Connection) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = 'data_version'").fetchone()
    return row[0] if row else None


def load_view(conn: psycopg.Connection, role: str) -> tuple[Corpus, Ledger]:
    """Build a corpus and ledger from exactly the rows the database lets `role` read."""
    with conn.transaction():
        policy_rows = conn.execute(
            """SELECT v.role,
                      coalesce(array_agg(a.visibility)
                               FILTER (WHERE a.visibility IS NOT NULL), '{}')
               FROM viewer_roles v LEFT JOIN access_rules a USING (role)
               GROUP BY v.role"""
        ).fetchall()
        policy = AccessPolicy({r: frozenset(levels) for r, levels in policy_rows})
        role = policy.role(role)  # raises UnknownRoleError before any data is read
        _scoped(conn, role)
        projects = conn.execute("SELECT project_id, name, levels FROM projects").fetchall()
        people = conn.execute("SELECT person_id, name, team, role FROM people").fetchall()
        rows = conn.execute(
            """SELECT record_id, kind, project_id, ts, author_id, visibility, title, status,
                      supersedes, channel, due_date, body, refs FROM records"""
        ).fetchall()
        claim_rows = conn.execute(
            """SELECT record_id, act, attribute, value, previous, reason, alternative,
                      confidence, method FROM claims"""
        ).fetchall()

    records = {
        r[0]: Record(
            record_id=r[0],
            kind=Kind(r[1]),
            project_id=r[2],
            timestamp=r[3],
            author_id=r[4],
            visibility=r[5],
            text=r[11],
            title=r[6],
            status=r[7],
            supersedes=r[8],
            channel=r[9],
            due_date=r[10],
            refs=tuple(r[12]),
        )
        for r in rows
    }
    corpus = Corpus(
        records=records,
        projects={p[0]: p[1] for p in projects},
        people={
            p[0]: {"person_id": p[0], "name": p[1], "team": p[2], "role": p[3]} for p in people
        },
        policy=policy,
        project_levels={p[0]: tuple(p[2]) for p in projects},
    )
    extractions = {
        c[0]: Extraction(
            act=Act(c[1]),
            attribute=c[2],
            value=c[3],
            previous=c[4],
            reason=c[5],
            alternative=c[6],
            confidence=float(c[7]),
            method=c[8],
        )
        for c in claim_rows
    }
    return corpus, Ledger(corpus, extractions)


def row_counts_as(conn: psycopg.Connection, role: str | None) -> dict[str, Any]:
    """Diagnostic: how many rows a role can see. Used by tests and `/ready`."""
    with conn.transaction():
        if role is not None:
            _scoped(conn, role)
        return {
            "records": conn.execute("SELECT count(*) FROM records").fetchone()[0],
            "claims": conn.execute("SELECT count(*) FROM claims").fetchone()[0],
        }
