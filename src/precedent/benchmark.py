"""Batch evaluation: run query sets, export answers, score against a key, and generate an
independent evaluation suite from document metadata.

Query files use the Practice_Queries columns: query_id, viewer_role, question, as_of and
optionally project_id. On evaluation day the jury's held-out sheet is run unchanged.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import openpyxl

from precedent.answer import Answer, ModelParser, ask
from precedent.corpus import Corpus, Kind, UnknownRoleError
from precedent.data import DatasetError
from precedent.ledger import Ledger, Status
from precedent.serialize import answer_dict

QUERY_COLUMNS = ("query_id", "viewer_role", "question", "as_of")


@dataclass(frozen=True)
class Query:
    query_id: str
    viewer_role: str
    question: str
    as_of: str
    project_id: str | None = None


@dataclass
class Result:
    query: Query
    answer: Answer | None = None
    error: str | None = None


def _rows(path: Path, required: Sequence[str], prefer: str) -> list[dict[str, Any]]:
    if not path.is_file():
        raise DatasetError(f"file not found: {path}")
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        if rows and not set(required) <= set(rows[0]):
            raise DatasetError(
                f"{path.name} is missing columns: {sorted(set(required) - set(rows[0]))}"
            )
        return rows
    if path.suffix.lower() in {".xlsx", ".xlsm"}:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            for name in sorted(wb.sheetnames, key=lambda n: n != prefer):
                raw = list(wb[name].iter_rows(values_only=True))
                if raw:
                    header = [str(h).strip() if h is not None else "" for h in raw[0]]
                    if set(required) <= set(header):
                        return [dict(zip(header, r, strict=False)) for r in raw[1:]]
        finally:
            wb.close()
        raise DatasetError(f"no sheet in {path.name} has columns {list(required)}")
    raise DatasetError(f"unsupported file type {path.suffix!r}; use .xlsx or .csv")


def _s(v: Any) -> str:
    return "" if v is None else str(v).strip()


def load_queries(path: str | Path) -> list[Query]:
    return [
        Query(
            _s(r["query_id"]),
            _s(r["viewer_role"]),
            _s(r["question"]),
            _s(r["as_of"]),
            _s(r.get("project_id")) or None,
        )
        for r in _rows(Path(path), QUERY_COLUMNS, "Practice_Queries")
        if _s(r.get("query_id"))
    ]


def run(
    corpus: Corpus, ledger: Ledger, queries: Iterable[Query], model: ModelParser | None = None
) -> list[Result]:
    out = []
    for q in queries:
        try:
            out.append(
                Result(
                    q,
                    ask(
                        q.question,
                        corpus,
                        ledger,
                        q.viewer_role,
                        q.as_of,
                        q.project_id,
                        model=model,
                    ),
                )
            )
        except (UnknownRoleError, DatasetError) as exc:
            out.append(Result(q, error=str(exc)))
    return out


FIELDS = [
    "query_id",
    "viewer_role",
    "as_of",
    "status",
    "value",
    "rationale",
    "sources",
    "answer",
    "error",
]


def write_outputs(results: Sequence[Result], out_dir: str | Path) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = out / "answers.csv", out / "answers.json"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in results:
            st = r.answer.state if r.answer else None
            w.writerow(
                {
                    "query_id": r.query.query_id,
                    "viewer_role": r.query.viewer_role,
                    "as_of": r.query.as_of,
                    "status": r.answer.status if r.answer else "error",
                    "value": st.current.value if st and st.current else "",
                    "rationale": st.rationale if st else "",
                    "sources": " ".join(st.primary_sources) if st else "",
                    "answer": r.answer.text if r.answer else "",
                    "error": r.error or "",
                }
            )
    json_path.write_text(
        json.dumps(
            [
                {
                    "query_id": r.query.query_id,
                    **(answer_dict(r.answer) if r.answer else {"error": r.error}),
                }
                for r in results
            ],
            indent=2,
        ),
        encoding="utf-8",
    )
    return {"csv": csv_path, "json": json_path}


# --- independent evaluation suite -------------------------------------------------------


@dataclass(frozen=True)
class Expectation:
    """Expected outcome derived from document metadata only: status, timestamps,
    supersedes links and visibility. No text is read, so this checks the text-based
    ledger against an independent source of truth."""

    project_id: str
    role: str
    as_of: datetime
    status: Status
    decision_doc: str | None


def synthesize_suite(corpus: Corpus) -> list[Expectation]:
    """For every project and role, probe just before, at and after each document event."""
    suite: list[Expectation] = []
    for pid in sorted(corpus.projects):
        docs = sorted(
            (r for r in corpus.by_project.get(pid, []) if r.kind is Kind.DOCUMENT),
            key=lambda r: (r.timestamp, r.record_id),
        )
        records = [r for r in corpus.by_project.get(pid, []) if r.timestamp is not None]
        if not records:
            continue
        probes = {min(r.timestamp for r in records) - timedelta(minutes=1)}
        for d in docs:
            probes |= {
                d.timestamp - timedelta(minutes=1),
                d.timestamp,
                d.timestamp + timedelta(hours=1),
            }
        for role in corpus.policy.allowed:
            readable = corpus.visible(role, corpus.by_project.get(pid, []))
            for t in sorted(probes):
                if not readable:
                    suite.append(Expectation(pid, role, t, Status.ACCESS_DENIED, None))
                    continue
                if not any(r.timestamp is not None and r.timestamp <= t for r in readable):
                    suite.append(Expectation(pid, role, t, Status.NO_RECORDS, None))
                    continue
                approved = [
                    d
                    for d in docs
                    if d.status == "Approved"
                    and d.timestamp <= t
                    and corpus.policy.can_see(role, d.visibility)
                ]
                replaced = {d.supersedes for d in approved if d.supersedes}
                live = [d for d in approved if d.record_id not in replaced]
                if not live:
                    suite.append(Expectation(pid, role, t, Status.NO_DECISION, None))
                else:
                    suite.append(Expectation(pid, role, t, Status.ANSWERED, live[-1].record_id))
    return suite


@dataclass
class SuiteReport:
    total: int
    passed: int
    failures: list[str]

    @property
    def accuracy(self) -> float:
        return self.passed / self.total if self.total else 0.0


def evaluate_suite(corpus: Corpus, ledger: Ledger, suite: Sequence[Expectation]) -> SuiteReport:
    failures = []
    for e in suite:
        s = ledger.resolve(e.project_id, e.as_of, e.role)
        got_doc = s.current.record_id if s.current else None
        if s.status is not e.status or got_doc != e.decision_doc:
            failures.append(
                f"{e.project_id} {e.role} {e.as_of:%Y-%m-%d %H:%M}: expected {e.status.value}/"
                f"{e.decision_doc}, got {s.status.value}/{got_doc}"
            )
    return SuiteReport(len(suite), len(suite) - len(failures), failures)
