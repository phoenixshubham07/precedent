"""Unified view of every organizational record, plus the access policy.

All four record kinds (documents, messages, meetings, tasks) are normalised into one
`Record` shape so that the ledger, retrieval and access control treat them uniformly.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from precedent.data import Dataset, DatasetError, parse_timestamp

DOC_REF = re.compile(r"\bD\d{3,}\b")


class Kind(StrEnum):
    DOCUMENT = "document"
    MESSAGE = "message"
    MEETING = "meeting"
    TASK = "task"


@dataclass(frozen=True)
class Record:
    record_id: str
    kind: Kind
    project_id: str
    timestamp: datetime | None  # tasks carry a due date instead of a creation time
    author_id: str
    visibility: str
    text: str
    title: str = ""
    status: str = ""  # documents: Approved/Draft/...; tasks: Open/In progress/Done
    supersedes: str = ""  # documents only
    channel: str = ""  # messages only
    due_date: datetime | None = None  # tasks only
    refs: tuple[str, ...] = ()  # document IDs this record points to


class UnknownRoleError(KeyError):
    def __str__(self) -> str:
        return f"unknown viewer role: {self.args[0]}"


@dataclass(frozen=True)
class AccessPolicy:
    """Role -> visibility levels the role may read (Access_Rules sheet)."""

    allowed: dict[str, frozenset[str]]

    @classmethod
    def from_rows(cls, rows: list[dict]) -> AccessPolicy:
        allowed: dict[str, frozenset[str]] = {}
        for r in rows:
            raw = str(r.get("allowed_visibility") or "").strip()
            levels = (
                frozenset()
                if raw.casefold() in {"", "none"}
                else frozenset(v.strip() for v in raw.split(";") if v.strip())
            )
            allowed[str(r["viewer_role"]).strip()] = levels
        return cls(allowed)

    def role(self, name: str) -> str:
        match = next((r for r in self.allowed if r.casefold() == name.strip().casefold()), None)
        if match is None:
            raise UnknownRoleError(name)
        return match

    def can_see(self, role: str, visibility: str) -> bool:
        return visibility in self.allowed[self.role(role)]


@dataclass
class Corpus:
    records: dict[str, Record]
    projects: dict[str, str]  # project_id -> name
    people: dict[str, dict]
    policy: AccessPolicy
    # Visibility levels present in each project. Not secret (it says nothing about the
    # contents) and computed from the full data at ingestion, so a corpus that holds
    # only one role's rows still knows which projects that role may not open.
    project_levels: dict[str, tuple[str, ...]] = field(default_factory=dict)
    by_project: dict[str, list[Record]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        grouped: dict[str, list[Record]] = defaultdict(list)
        for r in self.records.values():
            grouped[r.project_id].append(r)
        self.by_project = {
            pid: sorted(rs, key=lambda r: (r.timestamp or datetime.max, r.record_id))
            for pid, rs in grouped.items()
        }
        if not self.project_levels:
            self.project_levels = {
                pid: tuple(sorted({r.visibility for r in rs})) for pid, rs in grouped.items()
            }

    def can_open_project(self, role: str, project_id: str) -> bool:
        """A role may open a project if it may read at least one of its visibility levels."""
        if not self.policy.allowed[self.policy.role(role)]:
            return False  # a role that may read nothing opens nothing
        levels = self.project_levels.get(project_id, ())
        return not levels or any(self.policy.can_see(role, level) for level in levels)

    def visible(self, role: str, records: list[Record] | None = None) -> list[Record]:
        """Access control is applied here, before anything else sees a record."""
        pool = list(self.records.values()) if records is None else records
        return [r for r in pool if self.policy.can_see(role, r.visibility)]

    @classmethod
    def from_dataset(cls, ds: Dataset) -> Corpus:
        records: dict[str, Record] = {}

        def add(rec: Record) -> None:
            if rec.record_id in records:
                raise DatasetError(f"record ID {rec.record_id} is used twice")
            records[rec.record_id] = rec

        for d in ds.documents:
            body = str(d["body"] or "")
            add(
                Record(
                    record_id=str(d["doc_id"]),
                    kind=Kind.DOCUMENT,
                    project_id=str(d["project_id"]),
                    timestamp=parse_timestamp(d["timestamp"]),
                    author_id=str(d["author_id"]),
                    visibility=str(d["visibility"]),
                    text=body,
                    title=str(d["title"] or ""),
                    status=str(d["status"] or ""),
                    supersedes=str(d["supersedes_doc"] or ""),
                    refs=tuple(DOC_REF.findall(body)),
                )
            )
        for m in ds.messages:
            body = str(m["body"] or "")
            add(
                Record(
                    record_id=str(m["message_id"]),
                    kind=Kind.MESSAGE,
                    project_id=str(m["project_id"]),
                    timestamp=parse_timestamp(m["timestamp"]),
                    author_id=str(m["author_id"]),
                    visibility=str(m["visibility"]),
                    text=body,
                    channel=str(m["channel"] or ""),
                    refs=tuple(DOC_REF.findall(body)),
                )
            )
        for n in ds.meetings:
            body = str(n["transcript_excerpt"] or "")
            add(
                Record(
                    record_id=str(n["meeting_id"]),
                    kind=Kind.MEETING,
                    project_id=str(n["project_id"]),
                    timestamp=parse_timestamp(n["timestamp"]),
                    author_id=str(n["chair_id"]),
                    visibility=str(n["visibility"]),
                    text=body,
                    refs=tuple(DOC_REF.findall(body)),
                )
            )
        for t in ds.tasks:
            add(
                Record(
                    record_id=str(t["task_id"]),
                    kind=Kind.TASK,
                    project_id=str(t["project_id"]),
                    timestamp=None,
                    author_id=str(t["owner_id"]),
                    visibility=str(t["visibility"]),
                    text=str(t["title"] or ""),
                    title=str(t["title"] or ""),
                    status=str(t["status"] or ""),
                    due_date=parse_timestamp(t["due_date"], "due_date") if t["due_date"] else None,
                    refs=(str(t["source_doc"]),) if t["source_doc"] else (),
                )
            )
        return cls(
            records=records,
            projects={str(p["project_id"]): str(p["project"]) for p in ds.projects},
            people={str(p["person_id"]): p for p in ds.people},
            policy=AccessPolicy.from_rows(ds.access_rules),
        )
