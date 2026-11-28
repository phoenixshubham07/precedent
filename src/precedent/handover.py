"""Handover pack: what a departing employee leaves behind, and what needs attention.

PS-01 opens with this scenario: someone leaves, and their messages, tickets, meeting notes and
document versions remain. The pack turns one person's trail into a briefing for their
successor, built from the same classified records and ledger as every answer:

- decisions they authored, and whether each is still in force or was superseded;
- their open tasks, which need a new owner (and whether the task's source is outdated);
- questions they asked, each with the decision that answers it, or flagged as still open;
- ideas they proposed or floated that were never approved;
- outdated values they kept repeating after a newer decision;
- projects where they authored every approved decision: knowledge that leaves with them.

Everything is filtered by the reader's role first. Items the reader may not see are left out
without a trace (not even a count), so the pack never discloses restricted work.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from precedent.acts import Act
from precedent.corpus import Corpus, Kind, Record
from precedent.ledger import Ledger, Status


@dataclass
class HandoverItem:
    record_id: str
    project_id: str
    project_name: str
    summary: str
    timestamp: datetime | None = None
    status: str = ""


@dataclass
class HandoverPack:
    person_id: str
    person_name: str
    team: str
    role: str
    viewer_role: str
    as_of: datetime
    decisions: list[HandoverItem] = field(default_factory=list)
    open_tasks: list[HandoverItem] = field(default_factory=list)
    questions: list[HandoverItem] = field(default_factory=list)
    unapproved_ideas: list[HandoverItem] = field(default_factory=list)
    outdated_repeats: list[HandoverItem] = field(default_factory=list)
    sole_decision_owner_of: list[str] = field(default_factory=list)  # project IDs
    meetings_chaired: list[HandoverItem] = field(default_factory=list)

    @property
    def attention_count(self) -> int:
        still_open = sum(1 for q in self.questions if q.status == "open")
        return len(self.open_tasks) + still_open + len(self.sole_decision_owner_of)


class UnknownPersonError(KeyError):
    def __str__(self) -> str:
        return f"unknown person: {self.args[0]}"


def build_handover(
    corpus: Corpus, ledger: Ledger, person_id: str, viewer_role: str, as_of: datetime
) -> HandoverPack:
    viewer_role = corpus.policy.role(viewer_role)
    person = corpus.people.get(person_id)
    if person is None:
        raise UnknownPersonError(person_id)
    pack = HandoverPack(
        person_id=person_id,
        person_name=str(person.get("name") or person_id),
        team=str(person.get("team") or ""),
        role=str(person.get("role") or ""),
        viewer_role=viewer_role,
        as_of=as_of,
    )

    def readable(r: Record) -> bool:
        return corpus.policy.can_see(viewer_role, r.visibility) and corpus.can_open_project(
            viewer_role, r.project_id
        )

    def existed(r: Record) -> bool:
        return r.timestamp is None or r.timestamp <= as_of

    mine = [
        r
        for r in corpus.records.values()
        if r.author_id == person_id and readable(r) and existed(r)
    ]
    name = corpus.projects.get
    states: dict[str, object] = {}

    def state(pid: str):
        if pid not in states:
            states[pid] = ledger.resolve(pid, as_of, viewer_role)
        return states[pid]

    for r in sorted(mine, key=lambda r: (r.timestamp or datetime.max, r.record_id)):
        claim = ledger.claims.get(r.record_id)
        act = claim.act if claim else None
        ext = claim.extraction if claim else None
        item = HandoverItem(r.record_id, r.project_id, name(r.project_id, ""), "", r.timestamp)

        if r.kind is Kind.TASK:
            if r.status in {"Open", "In progress"}:
                src = r.refs[0] if r.refs else ""
                s = state(r.project_id)
                outdated = bool(src) and any(
                    h.record_id == src and h.superseded_by for h in getattr(s, "history", [])
                )
                item.summary = f"{r.title} ({r.status}"
                item.summary += f", due {r.due_date:%Y-%m-%d})" if r.due_date else ")"
                if outdated:
                    item.summary += f"; based on {src}, which has since been superseded"
                item.status = r.status
                pack.open_tasks.append(item)
            continue

        if (
            r.kind is Kind.DOCUMENT
            and act in {Act.DECISION, Act.REVISION}
            and r.status == "Approved"
        ):
            s = state(r.project_id)
            in_force = (
                getattr(s, "current", None) is not None and s.current.record_id == r.record_id
            )
            item.summary = f"{ext.attribute}: {ext.value}"
            item.status = "in force" if in_force else "superseded"
            pack.decisions.append(item)
        elif r.kind is Kind.MEETING:
            item.summary = r.text[:160]
            pack.meetings_chaired.append(item)
        elif act is Act.QUESTION:
            s = state(r.project_id)
            item.summary = r.text
            if getattr(s, "status", None) is Status.ANSWERED and s.current is not None:
                item.status = f"answered by {s.current.record_id}: {s.current.value}"
            else:
                item.status = "open"
            pack.questions.append(item)
        elif act in {Act.PROPOSAL, Act.ALTERNATIVE}:
            s = state(r.project_id)
            ever_approved = {h.value.casefold() for h in getattr(s, "history", [])}
            if ext and ext.value and ext.value.casefold() not in ever_approved:
                item.summary = f"{ext.value} ({act.value}, never approved)"
                pack.unapproved_ideas.append(item)
        elif act is Act.STALE:
            s = state(r.project_id)
            current = getattr(getattr(s, "current", None), "value", None)
            if ext and ext.value and current and ext.value.casefold() != current.casefold():
                item.summary = f"repeated '{ext.value}' while the approved value was '{current}'"
                pack.outdated_repeats.append(item)

    # Knowledge concentration: projects where every approved decision visible to the reader
    # was authored by this person.
    authors: dict[str, set[str]] = defaultdict(set)
    for r in corpus.records.values():
        if r.kind is Kind.DOCUMENT and r.status == "Approved" and readable(r) and existed(r):
            authors[r.project_id].add(r.author_id)
    pack.sole_decision_owner_of = sorted(p for p, a in authors.items() if a == {person_id})
    return pack
