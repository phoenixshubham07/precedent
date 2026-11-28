"""HTTP API. Versioned under /api/v1; operational probes at the root."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel, Field

from precedent import __version__, service
from precedent.answer import ask
from precedent.corpus import UnknownRoleError
from precedent.data import DatasetError, load_dataset
from precedent.serialize import answer_dict, record_dict, state_dict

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
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready() -> dict[str, object]:
    try:
        return {"status": "ready", "dataset": load_dataset().summary()}
    except DatasetError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/version", tags=["ops"])
def version() -> dict[str, str]:
    return {"version": __version__}


v1 = APIRouter(prefix="/api/v1")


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


def _guard(fn: Any) -> Any:
    try:
        return fn()
    except UnknownRoleError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@v1.post("/ask", tags=["knowledge"])
def ask_question(req: AskRequest) -> dict[str, Any]:
    """Answer as of a point in time, as seen by a role, with sources and rationale."""
    return _guard(
        lambda: answer_dict(
            ask(
                req.question,
                service.corpus(),
                service.ledger(),
                req.role,
                req.as_of,
                req.project_id,
            )
        )
    )


@v1.get("/projects", tags=["knowledge"])
def projects() -> list[dict[str, Any]]:
    c, ledger = service.corpus(), service.ledger()
    return [
        {"project_id": pid, "name": name, "attributes": ledger.attributes.get(pid, [])}
        for pid, name in sorted(c.projects.items())
    ]


@v1.get("/projects/{project_id}/state", tags=["knowledge"])
def project_state(project_id: str, role: str, as_of: datetime | None = None) -> dict[str, Any]:
    """The full resolved decision state, for the timeline view."""
    return _guard(
        lambda: state_dict(service.ledger().resolve(project_id, as_of or datetime.now(), role))
    )


@v1.get("/records/{record_id}", tags=["knowledge"])
def record(record_id: str, role: str) -> dict[str, Any]:
    """One source record, only if the role may read it. A hidden record and a missing one
    return the same 404, so existence is not disclosed."""
    c = service.corpus()
    rec = c.records.get(record_id)
    visible = rec is not None and _guard(lambda: c.policy.can_see(role, rec.visibility))
    if not visible:
        raise HTTPException(status_code=404, detail="record not found")
    return record_dict(c, record_id)


app.include_router(v1)
