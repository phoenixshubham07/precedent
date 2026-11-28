"""HTTP API. Versioned under /api/v1; operational probes at the root."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel

from aftershock import __version__
from aftershock.data import Dataset, DatasetError, load_dataset
from aftershock.graph import DependencyGraph
from aftershock.model import ChangeTypeError, UnknownComponentError
from aftershock.report import (
    AnalysisReport,
    AnalyzeRequest,
    ComponentOut,
    EdgeOut,
    RuleOptions,
    build_report,
    component_out,
)

app = FastAPI(
    title="Aftershock",
    version=__version__,
    description=(
        "Predict, quantify and verify the blast radius of a change to a service. "
        "Risk labels follow the published simulation rules; outputs are simulated risk "
        "exposure, not outage predictions."
    ),
)


@lru_cache(maxsize=1)
def get_dataset() -> Dataset:
    return load_dataset()


@lru_cache(maxsize=1)
def get_graph() -> DependencyGraph:
    return DependencyGraph.from_dataset(get_dataset())


def graph_dependency() -> DependencyGraph:
    try:
        return get_graph()
    except DatasetError as exc:
        raise HTTPException(status_code=503, detail=f"dataset unavailable: {exc}") from exc


Graph = Annotated[DependencyGraph, Depends(graph_dependency)]


# --- operational probes -------------------------------------------------------------------


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness: the process is up. Used by the container HEALTHCHECK."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready() -> dict[str, object]:
    """Readiness: the dataset loads and validates."""
    try:
        return {"status": "ready", "dataset": get_dataset().summary()}
    except DatasetError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/version", tags=["ops"])
def version() -> dict[str, str]:
    return {"version": __version__}


# --- v1 -----------------------------------------------------------------------------------

v1 = APIRouter(prefix="/api/v1")


class GraphOut(BaseModel):
    components: list[ComponentOut]
    edges: list[EdgeOut]


class PracticeChange(BaseModel):
    change_id: str
    component_id: str
    change_type: str
    urgency: str


@v1.get("/graph", response_model=GraphOut, tags=["graph"])
def graph(g: Graph) -> GraphOut:
    """Every component and dependency, with each edge's R4 risk level."""
    return GraphOut(
        components=[component_out(g, cid) for cid in sorted(g.components)],
        edges=[EdgeOut.of(e) for _, e in sorted(g.edges.items())],
    )


@v1.get("/components/{component_id}", response_model=ComponentOut, tags=["graph"])
def component(component_id: str, g: Graph) -> ComponentOut:
    if component_id not in g:
        raise HTTPException(status_code=404, detail=f"unknown component: {component_id}")
    return component_out(g, component_id)


@v1.get("/changes", response_model=list[PracticeChange], tags=["changes"])
def practice_changes() -> list[PracticeChange]:
    """The practice changes supplied with the dataset."""
    return [
        PracticeChange(
            change_id=str(c["change_id"]),
            component_id=str(c["component_id"]),
            change_type=str(c["change_type"]),
            urgency=str(c.get("urgency") or ""),
        )
        for c in get_dataset().changes
    ]


def _report(g: DependencyGraph, req: AnalyzeRequest) -> AnalysisReport:
    try:
        return build_report(g, req.component_id, req.change_type, req.rules, req.mitigation_limit)
    except UnknownComponentError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ChangeTypeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@v1.post("/analyze", response_model=AnalysisReport, tags=["changes"])
def analyze_change(req: AnalyzeRequest, g: Graph) -> AnalysisReport:
    """Blast radius, justifying paths, ranked mitigations, rollout plan and owners."""
    return _report(g, req)


@v1.get("/changes/{change_id}/analysis", response_model=AnalysisReport, tags=["changes"])
def analyze_practice_change(change_id: str, g: Graph) -> AnalysisReport:
    match = next((c for c in practice_changes() if c.change_id == change_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail=f"unknown change: {change_id}")
    return _report(
        g, AnalyzeRequest(component_id=match.component_id, change_type=match.change_type)
    )


@v1.get("/rules", response_model=RuleOptions, tags=["graph"])
def default_rules() -> RuleOptions:
    """Default interpretation of the ambiguous rules."""
    return RuleOptions()


app.include_router(v1)
