"""HTTP API. Versioned under /api/v1; operational probes at the root.

Every knowledge endpoint takes the viewer's role and works on that role's view: with the
PostgreSQL backend, the view holds only rows the database returned for the role.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from importlib import resources
from typing import Annotated, Any, TypeVar

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from precedent import __version__, auth, service
from precedent.answer import Answer, ask, compose
from precedent.corpus import Corpus, Kind, Record, UnknownRoleError
from precedent.data import DatasetError
from precedent.handover import UnknownPersonError, build_handover
from precedent.insights import catch_up, drift, evidence_profile
from precedent.ledger import DecisionState, Ledger, Status
from precedent.search import search
from precedent.serialize import (
    answer_dict,
    catch_up_dict,
    drift_list,
    evidence_dict,
    handover_dict,
    record_dict,
    search_dict,
    state_dict,
)

T = TypeVar("T")
OLLAMA_URL = "http://localhost:11434"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Load the question parser in the background so the first user does not wait for it.
    # Until it is ready, and if it never loads, questions are parsed by the rules.
    # One thread, one model at a time: concurrent first imports of transformers are not
    # thread-safe (found when both loaded in parallel and the verifier failed).
    def preload() -> None:
        service.load_question_parser()
        service.load_answer_verifier()

    threading.Thread(target=preload, name="preload-models", daemon=True).start()
    yield


app = FastAPI(
    title="Precedent",
    version=__version__,
    description=(
        "Organizational memory that knows what was decided, when, why, and who may know it. "
        "Access control is applied before retrieval; answers cite their source records."
    ),
    lifespan=lifespan,
)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready() -> dict[str, object]:
    """Readiness: the data source is reachable and loaded."""
    try:
        return {
            "status": "ready",
            **service.backend().health(),
            "question_parser": service.parser_status(),
            "answer_verifier": service.verifier_status(),
            "auth": auth.mode(),
        }
    except Exception as exc:  # any data-source failure means not ready
        raise HTTPException(status_code=503, detail=f"not ready: {exc}") from exc


@app.get("/version", tags=["ops"])
def version() -> dict[str, str]:
    return {"version": __version__}


v1 = APIRouter(prefix="/api/v1")


def _resolve_role(claimed: str | None, authorization: str | None) -> str:
    try:
        return auth.effective_role(claimed, authorization)
    except auth.AuthError as exc:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
        raise HTTPException(status_code=exc.status, detail=exc.message, headers=headers) from exc


def viewer_role(
    role: str | None = None, authorization: Annotated[str | None, Header()] = None
) -> str:
    """The role this request acts as: stated in demo mode, taken from a signed token in
    token mode (see precedent.auth)."""
    return _resolve_role(role, authorization)


Viewer = Annotated[str, Depends(viewer_role)]


def _view(role: str) -> tuple[Corpus, Ledger]:
    try:
        return service.backend().view(role)
    except UnknownRoleError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DatasetError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _guard(fn: Callable[[], T]) -> T:
    try:
        return fn()
    except UnknownRoleError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class AskRequest(BaseModel):
    question: str = Field(
        ...,
        examples=[
            "What is the current approved release window for Atlas checkout, and why did it change?"
        ],
    )
    role: str | None = Field(
        None, examples=["Staff"], description="Required in demo mode; must match the token"
    )
    as_of: datetime | None = Field(None, description="Point in time to answer for; default now")
    project_id: str | None = None
    rewrite: bool = Field(
        False,
        description="Also return a plain-English rewrite by a local LLM, shown only if every "
        "sentence passes verification (HHEM-2.1 + fact lock)",
    )


def _rewrite_block(a: Answer, corpus: Corpus) -> dict[str, Any]:
    if a.state is None or a.state.status is not Status.ANSWERED:
        return {"verified": False, "reason": "only approved answers are rewritten"}
    verifier = service.answer_verifier(wait=True)
    if verifier is None:
        return {"verified": False, "reason": "verifier unavailable"}
    from precedent.ml.verify import facts_from_state, llm_rewrite, verify_rewrite

    model = os.environ.get("PRECEDENT_REWRITE_MODEL", "qwen3:4b")
    # The model rephrases only the core (decision, what it replaced, why, sources); the lists
    # of unapproved and outdated values stay structured on screen and are never rephrased.
    started = time.perf_counter()
    try:
        text = llm_rewrite(
            compose(a.state, full=False),
            os.environ.get("PRECEDENT_OLLAMA_URL", OLLAMA_URL),
            model,
            approved_value=a.state.current.value if a.state.current else None,
        )
    except Exception as exc:  # the rewriter is optional: the cited answer always stands
        return {"verified": False, "reason": f"rewriter unavailable ({type(exc).__name__})"}
    # Evidence: the cited records, which the resolved state only ever lists if the role may
    # read them. The LLM saw only the composed answer.
    evidence = [corpus.records[r].text for r in a.state.primary_sources if r in corpus.records]
    v = verify_rewrite(a.text, evidence, text, verifier, facts_from_state(a.state))
    return {
        "verified": v.verified,
        "text": v.text,
        "rewrite": v.rewrite,
        "reason": v.reason,
        "checks": v.checks,
        "model": model,
        "verifier": "HHEM-2.1-open + fact lock",
        "seconds": round(time.perf_counter() - started, 2),
    }


@v1.post("/ask", tags=["knowledge"])
def ask_question(
    req: AskRequest, authorization: Annotated[str | None, Header()] = None
) -> dict[str, Any]:
    """Answer as of a point in time, as seen by a role, with sources and rationale."""
    role = _resolve_role(req.role, authorization)
    corpus, ledger = _view(role)
    a = _guard(
        lambda: ask(
            req.question,
            corpus,
            ledger,
            role,
            req.as_of,
            req.project_id,
            model=service.question_parser(),
        )
    )
    out = answer_dict(a)
    if a.state is not None:
        out["state"].update(_insights(ledger, a.state))
    if req.rewrite:
        out["rewrite"] = _rewrite_block(a, corpus)
    return out


@v1.get("/roles", tags=["knowledge"])
def roles(role: Viewer) -> list[dict[str, Any]]:
    """Roles whose read access is equal to or narrower than `role`'s. A viewer may compare
    answers only with roles that see less, never more."""
    corpus, _ = _view(role)
    policy = corpus.policy
    mine = policy.allowed[policy.role(role)]
    return [
        {"role": r, "can_read": sorted(levels)}
        for r, levels in sorted(policy.allowed.items(), key=lambda kv: (len(kv[1]), kv[0]))
        if levels <= mine
    ]


@v1.get("/projects", tags=["knowledge"])
def projects(role: Viewer) -> list[dict[str, Any]]:
    """Project names are not secret; a project's decision topics are shown only to roles
    that may open it."""
    corpus, ledger = _view(role)
    out = []
    for pid, name in sorted(corpus.projects.items()):
        can_open = corpus.can_open_project(role, pid)
        out.append(
            {
                "project_id": pid,
                "name": name,
                "accessible": can_open,
                "attributes": ledger.attributes.get(pid, []) if can_open else [],
            }
        )
    return out


@v1.get("/projects/{project_id}/state", tags=["knowledge"])
def project_state(project_id: str, role: Viewer, as_of: datetime | None = None) -> dict[str, Any]:
    """The full resolved decision state plus the composed answer, for the timeline view."""
    _, ledger = _view(role)
    state = _guard(lambda: ledger.resolve(project_id, as_of or datetime.now(), role))
    return {**state_dict(state), "answer": compose(state), **_insights(ledger, state)}


def _insights(ledger: Ledger, state: DecisionState) -> dict[str, Any]:
    """Evidence profile and drift: computed from the same role view as the answer."""
    return {
        "evidence": evidence_dict(evidence_profile(ledger, state)),
        "drift": drift_list(drift(ledger, state)),
    }


@v1.get("/changes", tags=["knowledge"])
def changes(role: Viewer, since: datetime, until: datetime | None = None) -> dict[str, Any]:
    """Catch-up: what changed in every decision the role may see between `since` and
    `until` (default now). Projects the role may not open are counted, never described."""
    _, ledger = _view(role)
    end = until or datetime.now()
    if end < since:
        raise HTTPException(status_code=422, detail="`until` must not be earlier than `since`")
    return catch_up_dict(_guard(lambda: catch_up(ledger, role, since, end)))


@v1.get("/projects/{project_id}/events", tags=["knowledge"])
def project_events(project_id: str, role: Viewer) -> dict[str, Any]:
    """Every dated record of a project the role may read, with its classified act: the
    points on the time-travel timeline. A project the role may not open yields no events."""
    corpus, ledger = _view(role)
    if project_id not in corpus.projects:
        raise HTTPException(status_code=404, detail=f"unknown project: {project_id}")
    if not corpus.can_open_project(role, project_id):
        return {"project_id": project_id, "accessible": False, "events": []}
    events = []
    for rec in corpus.visible(role, corpus.by_project.get(project_id, [])):
        claim = ledger.claims.get(rec.record_id)
        if rec.timestamp is None or claim is None:
            continue
        events.append(
            {
                "record_id": rec.record_id,
                "kind": rec.kind.value,
                "timestamp": rec.timestamp.isoformat(timespec="minutes"),
                "act": claim.act.value,
                "value": claim.extraction.value,
                "title": rec.title,
                "status": rec.status,
            }
        )
    return {
        "project_id": project_id,
        "accessible": True,
        "attributes": ledger.attributes.get(project_id, []),
        "events": events,
    }


@v1.get("/search", tags=["knowledge"])
def search_records(
    role: Viewer,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    as_of: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> dict[str, Any]:
    """Keyword search over the records `role` may read, as of a moment. Every hit carries its
    standing against the decision in force, and the decisions the hits are about are
    returned with them."""
    corpus, ledger = _view(role)
    result = _guard(lambda: search(ledger, q, role, as_of or datetime.now(), limit))
    return search_dict(result, corpus)


@v1.get("/span", tags=["knowledge"])
def span(role: Viewer) -> dict[str, str | None]:
    """First and last timestamp among the records `role` may read (both null if none), so
    clients can offer sensible default time windows."""
    corpus, _ = _view(role)
    times = [
        r.timestamp
        for r in corpus.visible(role, list(corpus.records.values()))
        if r.timestamp is not None
    ]
    if not times:
        return {"first": None, "last": None}
    return {
        "first": min(times).isoformat(timespec="minutes"),
        "last": max(times).isoformat(timespec="minutes"),
    }


@v1.get("/workbook", tags=["knowledge"])
def workbook(role: Viewer) -> dict[str, Any]:
    """The source workbook, sheet by sheet, with the columns of the original Excel file, as
    `role` may read it. Rows come from the role's view, so restricted rows are absent for
    roles that may not read them (they are not redacted in place: their IDs would leak)."""
    corpus, _ = _view(role)
    visible = corpus.visible(role, list(corpus.records.values()))
    by_kind: dict[Kind, list[Record]] = {k: [] for k in Kind}
    for r in sorted(visible, key=lambda r: (r.timestamp or datetime.max, r.record_id)):
        by_kind[r.kind].append(r)

    def day(d: datetime | None) -> str:
        return d.date().isoformat() if d else ""

    def stamp(d: datetime | None) -> str:
        return d.isoformat(sep=" ", timespec="minutes") if d else ""

    sheets = [
        (
            "Projects",
            ["project_id", "project", "can_open"],
            [
                [pid, name, "yes" if corpus.can_open_project(role, pid) else "no"]
                for pid, name in sorted(corpus.projects.items())
            ],
        ),
        (
            "People",
            ["person_id", "name", "team", "role"],
            [
                [pid, p.get("name"), p.get("team"), p.get("role")]
                for pid, p in sorted(corpus.people.items())
            ],
        ),
        (
            "Documents",
            [
                "doc_id",
                "project_id",
                "title",
                "status",
                "timestamp",
                "author_id",
                "visibility",
                "supersedes_doc",
                "body",
            ],
            [
                [
                    r.record_id,
                    r.project_id,
                    r.title,
                    r.status,
                    stamp(r.timestamp),
                    r.author_id,
                    r.visibility,
                    r.supersedes,
                    r.text,
                ]
                for r in by_kind[Kind.DOCUMENT]
            ],
        ),
        (
            "Messages",
            ["message_id", "project_id", "timestamp", "author_id", "channel", "visibility", "body"],
            [
                [
                    r.record_id,
                    r.project_id,
                    stamp(r.timestamp),
                    r.author_id,
                    r.channel,
                    r.visibility,
                    r.text,
                ]
                for r in by_kind[Kind.MESSAGE]
            ],
        ),
        (
            "Meetings",
            [
                "meeting_id",
                "project_id",
                "timestamp",
                "chair_id",
                "visibility",
                "transcript_excerpt",
            ],
            [
                [r.record_id, r.project_id, stamp(r.timestamp), r.author_id, r.visibility, r.text]
                for r in by_kind[Kind.MEETING]
            ],
        ),
        (
            "Tasks",
            [
                "task_id",
                "project_id",
                "owner_id",
                "title",
                "status",
                "due_date",
                "source_doc",
                "visibility",
            ],
            [
                [
                    r.record_id,
                    r.project_id,
                    r.author_id,
                    r.title,
                    r.status,
                    day(r.due_date),
                    r.refs[0] if r.refs else "",
                    r.visibility,
                ]
                for r in by_kind[Kind.TASK]
            ],
        ),
        (
            "Access_Rules",
            ["viewer_role", "allowed_visibility"],
            [
                [name, "; ".join(sorted(levels)) or "None"]
                for name, levels in sorted(corpus.policy.allowed.items())
            ],
        ),
    ]
    return {
        "role": corpus.policy.role(role),
        "sheets": [{"name": n, "columns": c, "rows": rows} for n, c, rows in sheets],
    }


@v1.get("/people", tags=["handover"])
def people(role: Viewer) -> list[dict[str, Any]]:
    """People in the organization (names and teams are not restricted)."""
    corpus, _ = _view(role)
    return [
        {"person_id": pid, "name": p.get("name"), "team": p.get("team"), "role": p.get("role")}
        for pid, p in sorted(corpus.people.items())
    ]


@v1.get("/people/{person_id}/handover", tags=["handover"])
def handover(person_id: str, role: Viewer, as_of: datetime | None = None) -> dict[str, Any]:
    """Handover pack for a departing employee, limited to what `role` may read."""
    corpus, ledger = _view(role)
    try:
        pack = build_handover(corpus, ledger, person_id, role, as_of or datetime.now())
    except UnknownPersonError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return handover_dict(pack)


@v1.get("/records/{record_id}", tags=["knowledge"])
def record(record_id: str, role: Viewer) -> dict[str, Any]:
    """One source record, only if the role may read it. A hidden record and a missing one
    return the same 404, so existence is not disclosed."""
    corpus, _ = _view(role)
    rec = corpus.records.get(record_id)
    if rec is None or not corpus.policy.can_see(role, rec.visibility):
        raise HTTPException(status_code=404, detail="record not found")
    return record_dict(corpus, record_id)


app.include_router(v1)

# The web UI: static files shipped inside the package, no external assets, so the demo
# works offline. Mounted last so API and ops routes take precedence.
app.mount(
    "/",
    StaticFiles(directory=str(resources.files("precedent").joinpath("web")), html=True),
    name="web",
)
