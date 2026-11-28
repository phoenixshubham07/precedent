"""JSON-ready views of answers, shared by the API, CLI, MCP server and benchmark."""

from __future__ import annotations

from typing import Any

from precedent.answer import Answer
from precedent.corpus import Corpus
from precedent.ledger import DecisionState, DecisionView, Mention


def _dt(value: Any) -> str | None:
    return value.isoformat(timespec="minutes") if value is not None else None


def _view(v: DecisionView) -> dict[str, Any]:
    return {
        "value": v.value,
        "record_id": v.record_id,
        "title": v.title,
        "decided_at": _dt(v.decided_at),
        "superseded_by": v.superseded_by,
    }


def _mention(m: Mention) -> dict[str, Any]:
    return {
        "value": m.value,
        "record_ids": list(m.record_ids),
        "first_seen": _dt(m.first_seen),
        "last_seen": _dt(m.last_seen),
    }


def state_dict(s: DecisionState) -> dict[str, Any]:
    return {
        "status": s.status.value,
        "project_id": s.project_id,
        "project_name": s.project_name,
        "attribute": s.attribute,
        "as_of": _dt(s.as_of),
        "role": s.role,
        "value": s.current.value if s.current else None,
        "decided_at": _dt(s.current.decided_at) if s.current else None,
        "rationale": s.rationale,
        "sources": s.primary_sources,
        "rationale_sources": s.rationale_sources,
        "superseded_sources": s.supporting_sources,
        "history": [_view(h) for h in s.history],
        "conflicts": [_view(c) for c in s.conflicts],
        "alternatives": [_mention(m) for m in s.alternatives],
        "stale": [_mention(m) for m in s.stale],
        "proposals": [_mention(m) for m in s.proposals],
        "open_questions": s.open_questions,
        "open_tasks": s.open_tasks,
        "confidence": s.confidence,
        "confidence_reasons": s.confidence_reasons,
    }


def answer_dict(a: Answer) -> dict[str, Any]:
    return {
        "question": a.question,
        "status": a.status,
        "answer": a.text,
        "parsed": {
            "project_id": a.parsed.project_id,
            "attribute": a.parsed.attribute,
            "as_of": _dt(a.parsed.as_of),
            "notes": a.parsed.notes,
        },
        "state": state_dict(a.state) if a.state else None,
    }


def record_dict(corpus: Corpus, record_id: str) -> dict[str, Any]:
    r = corpus.records[record_id]
    return {
        "record_id": r.record_id,
        "kind": r.kind.value,
        "project_id": r.project_id,
        "timestamp": _dt(r.timestamp),
        "author_id": r.author_id,
        "visibility": r.visibility,
        "title": r.title,
        "status": r.status,
        "text": r.text,
    }


def handover_dict(pack: Any) -> dict[str, Any]:
    def items(xs: list[Any]) -> list[dict[str, Any]]:
        return [
            {
                "record_id": i.record_id,
                "project_id": i.project_id,
                "project_name": i.project_name,
                "summary": i.summary,
                "timestamp": _dt(i.timestamp),
                "status": i.status,
            }
            for i in xs
        ]

    return {
        "person_id": pack.person_id,
        "person_name": pack.person_name,
        "team": pack.team,
        "role": pack.role,
        "viewer_role": pack.viewer_role,
        "as_of": _dt(pack.as_of),
        "attention_count": pack.attention_count,
        "sole_decision_owner_of": pack.sole_decision_owner_of,
        "decisions": items(pack.decisions),
        "open_tasks": items(pack.open_tasks),
        "questions": items(pack.questions),
        "unapproved_ideas": items(pack.unapproved_ideas),
        "outdated_repeats": items(pack.outdated_repeats),
        "meetings_chaired": items(pack.meetings_chaired),
    }


def evidence_dict(profile: Any) -> dict[str, Any]:
    return {
        "total": profile.total,
        "reliable": profile.reliable,
        "counts": profile.counts,
        "items": [
            {
                "record_id": i.record_id,
                "kind": i.kind,
                "act": i.act,
                "value": i.value,
                "at": _dt(i.at),
                "author_id": i.author_id,
                "author_name": i.author_name,
                "standing": i.standing.value,
            }
            for i in profile.items
        ],
    }


def drift_list(items: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "record_id": d.record_id,
            "at": _dt(d.at),
            "author_id": d.author_id,
            "author_name": d.author_name,
            "value": d.value,
            "kind": d.kind.value,
            "since": _dt(d.since),
            "hours_after": d.hours_after,
        }
        for d in items
    ]


def _brief(s: DecisionState) -> dict[str, Any]:
    return {
        "status": s.status.value,
        "value": s.current.value if s.current else None,
        "record_id": s.current.record_id if s.current else None,
        "decided_at": _dt(s.current.decided_at) if s.current else None,
    }


def catch_up_dict(cu: Any) -> dict[str, Any]:
    return {
        "role": cu.role,
        "since": _dt(cu.since),
        "until": _dt(cu.until),
        "not_visible": cu.not_visible,
        "changes": [
            {
                "kind": c.kind.value,
                "project_id": c.after.project_id,
                "project_name": c.after.project_name,
                "attribute": c.after.attribute,
                "at": _dt(c.at),
                "before": _brief(c.before),
                "after": {
                    **_brief(c.after),
                    "rationale": c.after.rationale,
                    "rationale_sources": c.after.rationale_sources,
                },
                "steps": [_view(v) for v in c.steps],
                "drift": drift_list(c.drift),
                "new_questions": c.new_questions,
            }
            for c in cu.changes
        ],
        "unchanged": [
            {
                "project_id": s.project_id,
                "project_name": s.project_name,
                "attribute": s.attribute,
                **_brief(s),
            }
            for s in cu.unchanged
        ],
    }


def search_dict(result: Any, corpus: Corpus) -> dict[str, Any]:
    def name(person_id: str | None) -> str | None:
        if not person_id:
            return None
        return corpus.people.get(person_id, {}).get("name") or person_id

    return {
        "query": result.query,
        "role": result.role,
        "as_of": _dt(result.as_of),
        "reliable": result.reliable,
        "hits": [
            {
                "record_id": h.record.record_id,
                "kind": h.record.kind.value,
                "project_id": h.record.project_id,
                "project_name": corpus.projects.get(h.record.project_id),
                "timestamp": _dt(h.record.timestamp),
                "author_id": h.record.author_id,
                "author_name": name(h.record.author_id),
                "title": h.record.title,
                "text": h.record.text,
                "act": h.act,
                "value": h.value,
                "standing": h.standing.value if h.standing else None,
                "score": h.score,
            }
            for h in result.hits
        ],
        "decisions": [
            {"project_id": d.project_id, "project_name": d.project_name, "attribute": d.attribute}
            | _brief(d)
            for d in result.decisions
        ],
    }
