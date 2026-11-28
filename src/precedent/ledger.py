"""The decision ledger: what the organization knew about a decision at any point in time.

Resolution for (project, attribute, as_of, role):

1. Access first. Only records the role may read are considered. If the role can read
   nothing in the project, the answer is a refusal that reveals no content.
2. Time second. Only records stamped at or before `as_of` exist yet.
3. Authority third. Approved decisions outrank meeting confirmations, which outrank
   proposals; rumours, stale echoes and questions never set the answer.
4. Supersession last. A decision is replaced by an explicit `supersedes` link or, failing
   that, by a later approved decision for the same attribute. Two live approved
   decisions with different values are reported as a conflict, not silently resolved.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from precedent.acts import Act, Extraction, classify
from precedent.corpus import Corpus, Kind, Record


class Status(StrEnum):
    ANSWERED = "answered"
    CONFLICT = "conflict"  # two live approved decisions disagree
    NO_DECISION = "no_approved_decision"  # records exist, nothing approved yet
    NO_RECORDS = "no_records"  # nothing visible exists yet for this project
    ACCESS_DENIED = "access_denied"
    UNKNOWN_PROJECT = "unknown_project"


@dataclass(frozen=True)
class Claim:
    record: Record
    extraction: Extraction

    @property
    def act(self) -> Act:
        return self.extraction.act

    @property
    def value(self) -> str | None:
        return self.extraction.value

    @property
    def at(self) -> datetime:
        assert self.record.timestamp is not None
        return self.record.timestamp


@dataclass(frozen=True)
class DecisionView:
    value: str
    record_id: str
    decided_at: datetime
    title: str
    superseded_by: str | None = None


@dataclass(frozen=True)
class Mention:
    value: str
    record_ids: tuple[str, ...]
    first_seen: datetime
    last_seen: datetime


@dataclass
class DecisionState:
    status: Status
    project_id: str
    project_name: str
    attribute: str | None
    as_of: datetime
    role: str
    current: DecisionView | None = None
    rationale: str | None = None
    rationale_sources: list[str] = field(default_factory=list)
    confirmations: list[str] = field(default_factory=list)  # meetings agreeing with current
    contradicting_confirmations: list[str] = field(default_factory=list)
    history: list[DecisionView] = field(default_factory=list)  # oldest first, incl. current
    conflicts: list[DecisionView] = field(default_factory=list)
    alternatives: list[Mention] = field(default_factory=list)  # unapproved values in circulation
    stale: list[Mention] = field(default_factory=list)  # outdated values still repeated
    proposals: list[Mention] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    open_tasks: list[str] = field(default_factory=list)
    confidence: float = 0.0
    confidence_reasons: list[str] = field(default_factory=list)

    @property
    def primary_sources(self) -> list[str]:
        """The records that establish the answer: decision, then confirmations."""
        if self.current is None:
            return []
        out = [self.current.record_id, *self.confirmations]
        return list(dict.fromkeys(out))

    @property
    def supporting_sources(self) -> list[str]:
        return [h.record_id for h in self.history if h.superseded_by]


def _norm(s: str | None) -> str:
    return " ".join((s or "").casefold().split())


class Ledger:
    def __init__(self, corpus: Corpus, extractions: dict[str, Extraction] | None = None) -> None:
        """`extractions` lets a caller supply acts computed at ingestion (for example,
        loaded from the database); otherwise every record is classified here."""
        self.corpus = corpus
        self.claims: dict[str, Claim] = {
            rid: Claim(rec, extractions[rid] if extractions is not None else classify(rec))
            for rid, rec in corpus.records.items()
            if rec.kind is not Kind.TASK and (extractions is None or rid in extractions)
        }
        # Attribute vocabulary is learned from the corpus, not hard-coded: every
        # proposal, decision, revision and confirmation names the attribute it sets.
        attrs: dict[str, set[str]] = defaultdict(set)
        setting_acts = {Act.PROPOSAL, Act.DECISION, Act.REVISION, Act.CONFIRMATION}
        for c in self.claims.values():
            if c.act in setting_acts and c.extraction.attribute:
                attrs[c.record.project_id].add(_norm(c.extraction.attribute))
        self.attributes: dict[str, list[str]] = {p: sorted(a) for p, a in attrs.items()}

    @property
    def vocabulary(self) -> list[str]:
        return sorted({a for attrs in self.attributes.values() for a in attrs})

    def _attribute_of(self, claim: Claim, project_attrs: list[str]) -> str | None:
        """Claims that do not name their attribute (stale echoes, alternatives) belong to
        the project's attribute when the project has exactly one."""
        if claim.extraction.attribute:
            return _norm(claim.extraction.attribute)
        return project_attrs[0] if len(project_attrs) == 1 else None

    def resolve(
        self,
        project_id: str,
        as_of: datetime,
        role: str,
        attribute: str | None = None,
    ) -> DecisionState:
        role = self.corpus.policy.role(role)
        name = self.corpus.projects.get(project_id)
        if name is None:
            return DecisionState(Status.UNKNOWN_PROJECT, project_id, "", attribute, as_of, role)

        everything = self.corpus.by_project.get(project_id, [])
        readable = self.corpus.visible(role, everything)
        if not self.corpus.can_open_project(role, project_id) or (everything and not readable):
            return DecisionState(Status.ACCESS_DENIED, project_id, name, attribute, as_of, role)

        project_attrs = self.attributes.get(project_id, [])
        attribute = _norm(attribute) if attribute else (project_attrs[0] if project_attrs else None)
        state = DecisionState(Status.NO_RECORDS, project_id, name, attribute, as_of, role)

        existing = [r for r in readable if r.timestamp is not None and r.timestamp <= as_of]
        if not existing:
            return state

        claims = self._claims_about(existing, project_id, attribute)

        # Only approved documents decide. A chat message saying "X was approved" is
        # hearsay, and a document's status metadata outranks its wording.
        decisions = [
            c
            for c in claims
            if c.act in {Act.DECISION, Act.REVISION}
            and c.record.kind is Kind.DOCUMENT
            and c.record.status == "Approved"
            and c.value
        ]
        decisions.sort(key=lambda c: (c.at, c.record.record_id))

        superseded_by: dict[str, str] = {}
        for c in decisions:
            target = c.record.supersedes
            if target and any(d.record.record_id == target for d in decisions):
                superseded_by[target] = c.record.record_id
        # Implicit supersession: a later approved decision replaces any earlier one it
        # does not explicitly reference, as long as it is not itself superseded.
        live = [c for c in decisions if c.record.record_id not in superseded_by]
        if len(live) > 1:
            latest = live[-1]
            disagreeing = [c for c in live[:-1] if _norm(c.value) != _norm(latest.value)]
            explicit_chain = latest.record.supersedes or latest.act is Act.REVISION
            if explicit_chain or not disagreeing:
                for c in live[:-1]:
                    superseded_by[c.record.record_id] = latest.record.record_id
                live = [latest]

        def view(c: Claim) -> DecisionView:
            return DecisionView(
                value=c.value or "",
                record_id=c.record.record_id,
                decided_at=c.at,
                title=c.record.title,
                superseded_by=superseded_by.get(c.record.record_id),
            )

        state.history = [view(c) for c in decisions]

        def mentions(acts: set[Act], after: datetime | None = None) -> list[Mention]:
            groups: dict[str, list[Claim]] = defaultdict(list)
            for c in claims:
                if c.act in acts and c.value and (after is None or c.at >= after):
                    groups[_norm(c.value)].append(c)
            out = [
                Mention(
                    value=g[0].value or "",
                    record_ids=tuple(x.record.record_id for x in g),
                    first_seen=min(x.at for x in g),
                    last_seen=max(x.at for x in g),
                )
                for g in groups.values()
            ]
            return sorted(out, key=lambda m: (m.first_seen, m.value))

        state.open_questions = [c.record.record_id for c in claims if c.act is Act.QUESTION]
        state.open_tasks = sorted(
            r.record_id
            for r in readable
            if r.kind is Kind.TASK
            and r.status in {"Open", "In progress"}
            and (not r.refs or self._exists(r.refs[0], readable, as_of))
        )

        if not live:
            state.status = Status.NO_DECISION
            state.proposals = mentions({Act.PROPOSAL})
            state.alternatives = mentions({Act.ALTERNATIVE})
            state.confidence = 0.0
            state.confidence_reasons = ["no approved decision exists yet"]
            return state

        if len(live) > 1:
            state.status = Status.CONFLICT
            state.conflicts = [view(c) for c in live]
            state.confidence = 0.3
            state.confidence_reasons = [
                "approved decisions disagree and none supersedes the other: "
                + ", ".join(c.record.record_id for c in live)
            ]
            return state

        current = live[0]
        state.status = Status.ANSWERED
        state.current = view(current)

        meetings = [c for c in claims if c.act is Act.CONFIRMATION and c.value]
        agreeing = [c for c in meetings if _norm(c.value) == _norm(current.value)]
        disagreeing = [c for c in meetings if c.at >= current.at and c not in agreeing]
        state.confirmations = [c.record.record_id for c in agreeing]
        state.contradicting_confirmations = [c.record.record_id for c in disagreeing]

        if current.extraction.reason:
            state.rationale = current.extraction.reason
            state.rationale_sources = [current.record.record_id]
        reasons = [c.extraction.reason for c in agreeing if c.extraction.reason]
        if not state.rationale and reasons:
            state.rationale = reasons[0]
        state.rationale_sources += [c.record.record_id for c in agreeing if c.extraction.reason]
        if not state.rationale and len(state.history) == 1:
            state.rationale = "initial approval; no change has been recorded"

        current_v = _norm(current.value)
        state.alternatives = [m for m in mentions({Act.ALTERNATIVE}) if _norm(m.value) != current_v]
        state.stale = [m for m in mentions({Act.STALE}) if _norm(m.value) != current_v]

        score, why = 0.6, ["approved decision record"]
        if agreeing:
            score += 0.3
            why.append(f"confirmed in {', '.join(state.confirmations)}")
        if state.rationale_sources:
            score += 0.1
            why.append("rationale recorded")
        if disagreeing:
            score -= 0.4
            why.append(f"contradicted by {', '.join(state.contradicting_confirmations)}")
        state.confidence = round(max(0.0, min(1.0, score)), 2)
        state.confidence_reasons = why
        return state

    def _claims_about(
        self, existing: list[Record], project_id: str, attribute: str | None
    ) -> list[Claim]:
        project_attrs = self.attributes.get(project_id, [])
        return [
            self.claims[r.record_id]
            for r in existing
            if r.record_id in self.claims
            and self._attribute_of(self.claims[r.record_id], project_attrs) == attribute
        ]

    def evidence(self, state: DecisionState) -> list[Claim]:
        """Every claim that states a value for the decision behind `state`, under the same
        limits as the resolution: records the role may read, stamped no later than
        `state.as_of`. A refused or unknown project has no evidence."""
        if state.status in {Status.ACCESS_DENIED, Status.UNKNOWN_PROJECT}:
            return []
        if not self.corpus.can_open_project(state.role, state.project_id):
            return []
        readable = self.corpus.visible(state.role, self.corpus.by_project.get(state.project_id, []))
        existing = [r for r in readable if r.timestamp is not None and r.timestamp <= state.as_of]
        claims = self._claims_about(existing, state.project_id, state.attribute)
        return sorted((c for c in claims if c.value), key=lambda c: (c.at, c.record.record_id))

    @staticmethod
    def _exists(record_id: str, readable: list[Record], as_of: datetime) -> bool:
        rec = next((r for r in readable if r.record_id == record_id), None)
        return rec is not None and rec.timestamp is not None and rec.timestamp <= as_of
