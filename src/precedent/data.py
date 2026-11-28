"""Load and validate the PS-01 participant workbook.

Loading fails loudly on schema problems so bad data never reaches the ledger.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

DEFAULT_DATASET = Path("data/raw/PS01_Missing_Context.xlsx")
DATASET_ENV_VAR = "PRECEDENT_DATASET"

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "People": ("person_id", "name", "team", "role"),
    "Projects": ("project_id", "project"),
    "Documents": (
        "doc_id",
        "project_id",
        "title",
        "status",
        "timestamp",
        "author_id",
        "visibility",
        "supersedes_doc",
        "body",
    ),
    "Messages": (
        "message_id",
        "project_id",
        "timestamp",
        "author_id",
        "channel",
        "visibility",
        "body",
    ),
    "Tasks": (
        "task_id",
        "project_id",
        "owner_id",
        "title",
        "status",
        "due_date",
        "source_doc",
        "visibility",
    ),
    "Meetings": (
        "meeting_id",
        "project_id",
        "timestamp",
        "chair_id",
        "visibility",
        "transcript_excerpt",
    ),
    "Practice_Queries": ("query_id", "project_id", "viewer_role", "question", "as_of"),
    "Access_Rules": ("viewer_role", "allowed_visibility"),
}

Row = dict[str, Any]


class DatasetError(ValueError):
    """Raised when the workbook is missing or does not match the expected schema."""


@dataclass(frozen=True)
class Dataset:
    people: list[Row]
    projects: list[Row]
    documents: list[Row]
    messages: list[Row]
    tasks: list[Row]
    meetings: list[Row]
    practice_queries: list[Row]
    access_rules: list[Row]

    def summary(self) -> dict[str, int]:
        return {name: len(getattr(self, name)) for name in self.__dataclass_fields__}


def resolve_path(path: str | os.PathLike[str] | None = None) -> Path:
    """Explicit argument, then $PRECEDENT_DATASET, then the repo default."""
    if path is not None:
        return Path(path)
    return Path(os.environ.get(DATASET_ENV_VAR, DEFAULT_DATASET))


def parse_timestamp(value: Any, field: str = "timestamp") -> datetime:
    """Workbook timestamps are naive local time (IST). Accept datetime or ISO text."""
    if isinstance(value, datetime):
        return value
    if value is None or str(value).strip() == "":
        raise DatasetError(f"missing {field}")
    try:
        return datetime.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise DatasetError(f"bad {field}: {value!r}") from exc


def _read_sheet(workbook: Any, sheet: str) -> list[Row]:
    if sheet not in workbook.sheetnames:
        raise DatasetError(f"missing sheet: {sheet}")
    rows = list(workbook[sheet].iter_rows(values_only=True))
    if not rows:
        raise DatasetError(f"sheet is empty: {sheet}")
    header = tuple(str(h).strip() if h is not None else "" for h in rows[0])
    missing = [c for c in REQUIRED_COLUMNS[sheet] if c not in header]
    if missing:
        raise DatasetError(f"sheet {sheet} is missing columns: {missing}")
    return [
        dict(zip(header, values, strict=False))
        for values in rows[1:]
        if any(v is not None for v in values)
    ]


def _check(ds: Dataset) -> None:
    projects = {p["project_id"] for p in ds.projects}
    people = {p["person_id"] for p in ds.people}
    docs = {d["doc_id"] for d in ds.documents}
    for sheet, rows, id_col in (
        ("Documents", ds.documents, "doc_id"),
        ("Messages", ds.messages, "message_id"),
        ("Tasks", ds.tasks, "task_id"),
        ("Meetings", ds.meetings, "meeting_id"),
    ):
        ids = [r[id_col] for r in rows]
        if len(ids) != len(set(ids)):
            raise DatasetError(f"duplicate {id_col} in {sheet}")
        for r in rows:
            if r["project_id"] not in projects:
                raise DatasetError(f"{sheet} {r[id_col]} references unknown project")
    for d in ds.documents:
        if d["supersedes_doc"] and d["supersedes_doc"] not in docs:
            raise DatasetError(f"{d['doc_id']} supersedes unknown document {d['supersedes_doc']}")
        if d["author_id"] not in people:
            raise DatasetError(f"{d['doc_id']} has unknown author {d['author_id']}")
    for t in ds.tasks:
        if t["source_doc"] and t["source_doc"] not in docs:
            raise DatasetError(f"task {t['task_id']} references unknown document")


def load_dataset(path: str | os.PathLike[str] | None = None) -> Dataset:
    resolved = resolve_path(path)
    if not resolved.is_file():
        raise DatasetError(f"dataset not found: {resolved}")
    workbook = openpyxl.load_workbook(resolved, read_only=True, data_only=True)
    try:
        ds = Dataset(**{name.lower(): _read_sheet(workbook, name) for name in REQUIRED_COLUMNS})
    finally:
        workbook.close()
    _check(ds)
    return ds
