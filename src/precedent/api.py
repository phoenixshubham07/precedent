"""HTTP API. Versioned under /api/v1; operational probes at the root.

Every knowledge endpoint takes the viewer's role and works on that role's view: with the
PostgreSQL backend, the view holds only rows the database returned for the role.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, TypeVar

from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel, Field

from precedent import __version__, service
from precedent.answer import ask
from precedent.corpus import Corpus, UnknownRoleError
from precedent.data import DatasetError
from precedent.ledger import Ledger
from precedent.serialize import answer_dict, record_dict, state_dict

T = TypeVar("T")

app = FastAPI(
    title="Precedent",
    version=__version__,
    description=(
        "Organizational memory that knows what was decided, when, why, and who may know it. "
        "Access control is applied before retrieval; answers cite their source records."
    ),
)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready() -> dict[str, object]:
    """Readiness: the data source is reachable and loaded."""
    try:
        return {"status": "ready", **service.backend().health()}
    except Exception as exc:  # any data-source failure means not ready
        raise HTTPException(status_code=503, detail=f"not ready: {exc}") from exc


@app.get("/version", tags=["ops"])
def version() -> dict[str, str]:
    return {"version": __version__}


v1 = APIRouter(prefix="/api/v1")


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
    role: str = Field(..., examples=["Staff"])
    as_of: datetime | None = Field(None, description="Point in time to answer for; default now")
    project_id: str | None = None


@v1.post("/ask", tags=["knowledge"])
def ask_question(req: AskRequest) -> dict[str, Any]:
    """Answer as of a point in time, as seen by a role, with sources and rationale."""
    corpus, ledger = _view(req.role)
    return _guard(
        lambda: answer_dict(ask(req.question, corpus, ledger, req.role, req.as_of, req.project_id))
    )


@v1.get("/projects", tags=["knowledge"])
def projects(role: str) -> list[dict[str, Any]]:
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
def project_state(project_id: str, role: str, as_of: datetime | None = None) -> dict[str, Any]:
    """The full resolved decision state, for the timeline view."""
    _, ledger = _view(role)
    return _guard(lambda: state_dict(ledger.resolve(project_id, as_of or datetime.now(), role)))


@v1.get("/records/{record_id}", tags=["knowledge"])
def record(record_id: str, role: str) -> dict[str, Any]:
    """One source record, only if the role may read it. A hidden record and a missing one
    return the same 404, so existence is not disclosed."""
    corpus, _ = _view(role)
    rec = corpus.records.get(record_id)
    if rec is None or not corpus.policy.can_see(role, rec.visibility):
        raise HTTPException(status_code=404, detail="record not found")
    return record_dict(corpus, record_id)


app.include_router(v1)
