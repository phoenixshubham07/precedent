"""What the records say about a decision, beyond the answer itself.

Each view is computed from a resolved `DecisionState` and the ledger's role view, so it
sees exactly the records the resolution saw: only those the role may read, and only those
that existed at the requested moment.

- Evidence profile: every record that states a value for the decision, ranked by how it
  relates to the decision in force. This is what a search for the topic returns; the
  profile says which of those records a reader can rely on.
- Drift: records written after a value was replaced that still state the old value, or
  that push a value nobody approved. Their authors are probably working from wrong
  information and should be told.
- Catch-up: what changed in every decision the role may see between two moments, for
  someone returning from leave or joining a team.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from precedent.acts import Act
from precedent.ledger import Claim, DecisionState, DecisionView, Ledger, Status


class Standing(StrEnum):
    IN_FORCE = "in_force"  # the approved record that sets the current value
    AGREES = "agrees"  # states the value in force
    SUPERSEDED = "superseded"  # an approved decision that was later replaced
    OUTDATED = "outdated"  # repeats a value that has been replaced
    UNAPPROVED = "unapproved"  # states a value nobody approved
    DISPUTED = "disputed"  # one of two live approved decisions that disagree
    UNRESOLVED = "unresolved"  # nothing is approved yet to compare with


RELIABLE = {Standing.IN_FORCE, Standing.AGREES}


def _norm(s: str | None) -> str:
    return " ".join((s or "").casefold().split())


def _person(ledger: Ledger, person_id: str | None) -> str:
    if not person_id:
        return "unknown author"
    return ledger.corpus.people.get(person_id, {}).get("name") or person_id


@dataclass(frozen=True)
class EvidenceItem:
    record_id: str
    kind: str
    act: str
    value: str
    at: datetime
    author_id: str | None
    author_name: str
    standing: Standing


@dataclass
class EvidenceProfile:
    items: list[EvidenceItem] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.items)

    @property
    def reliable(self) -> int:
        return sum(1 for i in self.items if i.standing in RELIABLE)

    @property
    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for i in self.items:
            out[i.standing.value] = out.get(i.standing.value, 0) + 1
        return out


def _replaced_at(state: DecisionState) -> dict[str, datetime]:
    """For each value that was once in force and has been replaced: when it was replaced."""
    by_id = {h.record_id: h for h in state.history}
    current = _norm(state.current.value) if state.current else None
    out: dict[str, datetime] = {}
    for h in state.history:
        if h.superseded_by and h.superseded_by in by_id and _norm(h.value) != current:
            when = by_id[h.superseded_by].decided_at
            key = _norm(h.value)
            out[key] = min(out.get(key, when), when)
    return out


def _standing(c: Claim, state: DecisionState, replaced: dict[str, datetime]) -> Standing:
    rid = c.record.record_id
    if state.current is not None and rid == state.current.record_id:
        return Standing.IN_FORCE
    if any(h.record_id == rid and h.superseded_by for h in state.history):
        return Standing.SUPERSEDED
    if state.status is Status.CONFLICT:
        if any(v.record_id == rid for v in state.conflicts):
            return Standing.DISPUTED
        return Standing.UNRESOLVED
    if state.current is None:
        return Standing.UNRESOLVED
    value = _norm(c.value)
    if value == _norm(state.current.value):
        return Standing.AGREES
    if value in replaced:
        return Standing.OUTDATED
    return Standing.UNAPPROVED


def evidence_profile(ledger: Ledger, state: DecisionState) -> EvidenceProfile:
    replaced = _replaced_at(state)
    return EvidenceProfile(
        [
            EvidenceItem(
                record_id=c.record.record_id,
                kind=c.record.kind.value,
                act=c.act.value,
                value=c.value or "",
                at=c.at,
                author_id=c.record.author_id,
                author_name=_person(ledger, c.record.author_id),
                standing=_standing(c, state, replaced),
            )
            for c in ledger.evidence(state)
        ]
    )


class DriftKind(StrEnum):
    REPEATS_REPLACED = "repeats_replaced"  # states a value after it was replaced
    CONTRADICTS = "contradicts"  # pushes an unapproved value after the decision


@dataclass(frozen=True)
class DriftItem:
    record_id: str
    at: datetime
    author_id: str | None
    author_name: str
    value: str
    kind: DriftKind
    since: datetime  # when the value stopped being (or never was) the answer
    hours_after: float


def drift(ledger: Ledger, state: DecisionState) -> list[DriftItem]:
    """Records that disagree with the decision in force and were written after it was
    made, oldest first. Only an answered state can drift: with no decision, or with two
    disagreeing decisions, there is no single value to be out of date with."""
    if state.status is not Status.ANSWERED or state.current is None:
        return []
    replaced = _replaced_at(state)
    decided_at = state.current.decided_at
    out: list[DriftItem] = []
    for c in ledger.evidence(state):
        standing = _standing(c, state, replaced)
        if standing is Standing.OUTDATED:
            since = replaced[_norm(c.value)]
            kind = DriftKind.REPEATS_REPLACED
        elif standing is Standing.UNAPPROVED and c.act is not Act.PROPOSAL:
            since = decided_at
            kind = DriftKind.CONTRADICTS
        else:
            continue
        if c.at <= since:
            continue
        out.append(
            DriftItem(
                record_id=c.record.record_id,
                at=c.at,
                author_id=c.record.author_id,
                author_name=_person(ledger, c.record.author_id),
                value=c.value or "",
                kind=kind,
                since=since,
                hours_after=round((c.at - since).total_seconds() / 3600, 1),
            )
        )
    return out


class ChangeKind(StrEnum):
    DECIDED = "decided"  # nothing was approved before; now a value is
    CHANGED = "changed"  # the approved value is different
    REAPPROVED = "reapproved"  # approved again, ending on the same value
    CONFLICT = "conflict"  # approved decisions now disagree
    OPENED = "opened"  # discussion started; nothing approved yet


@dataclass(frozen=True)
class Change:
    kind: ChangeKind
    before: DecisionState
    after: DecisionState
    steps: list[DecisionView]  # approvals made during the window, oldest first
    drift: list[DriftItem]
    new_questions: list[str]

    @property
    def at(self) -> datetime | None:
        return self.steps[-1].decided_at if self.steps else None


@dataclass
class CatchUp:
    role: str
    since: datetime
    until: datetime
    changes: list[Change] = field(default_factory=list)
    unchanged: list[DecisionState] = field(default_factory=list)
    not_visible: int = 0


def _key(s: DecisionState) -> tuple[str, str | None, tuple[str, ...]]:
    return (
        s.status.value,
        _norm(s.current.value) if s.current else None,
        tuple(sorted(c.record_id for c in s.conflicts)),
    )


def _kind(before: DecisionState, after: DecisionState) -> ChangeKind:
    if after.status is Status.CONFLICT:
        return ChangeKind.CONFLICT
    if after.current is None:
        return ChangeKind.OPENED
    if before.current is None:
        return ChangeKind.DECIDED
    if _norm(before.current.value) != _norm(after.current.value):
        return ChangeKind.CHANGED
    return ChangeKind.REAPPROVED


def catch_up(ledger: Ledger, role: str, since: datetime, until: datetime) -> CatchUp:
    """Every decision the role may see, compared between `since` and `until`."""
    if until < since:
        raise ValueError("`until` must not be earlier than `since`")
    corpus = ledger.corpus
    role = corpus.policy.role(role)
    out = CatchUp(role=role, since=since, until=until)
    for pid in sorted(corpus.projects):
        if not corpus.can_open_project(role, pid):
            out.not_visible += 1
            continue
        for attribute in ledger.attributes.get(pid, []):
            before = ledger.resolve(pid, since, role, attribute)
            after = ledger.resolve(pid, until, role, attribute)
            if after.status in {Status.ACCESS_DENIED, Status.NO_RECORDS}:
                continue
            steps = [h for h in after.history if since < h.decided_at <= until]
            if _key(before) == _key(after) and not steps:
                out.unchanged.append(after)
                continue
            new_questions = [
                q
                for q in after.open_questions
                if (ts := corpus.records[q].timestamp) is not None and since < ts <= until
            ]
            out.changes.append(
                Change(
                    kind=_kind(before, after),
                    before=before,
                    after=after,
                    steps=steps,
                    drift=drift(ledger, after),
                    new_questions=new_questions,
                )
            )
    out.changes.sort(key=lambda c: (c.at or until, c.after.project_id))
    return out
