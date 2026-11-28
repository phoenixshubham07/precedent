"""HTTP API. Analysis endpoints are added as each layer lands (see docs/roadmap.md)."""

from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException

from aftershock import __version__
from aftershock.data import Dataset, DatasetError, load_dataset

app = FastAPI(
    title="Aftershock",
    version=__version__,
    description="Predict, quantify and verify the blast radius of a change.",
)


@lru_cache(maxsize=1)
def get_dataset() -> Dataset:
    return load_dataset()


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness: the process is up. Used by the container HEALTHCHECK."""
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, object]:
    """Readiness: the dataset loads and validates."""
    try:
        return {"status": "ready", "dataset": get_dataset().summary()}
    except DatasetError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/version")
def version() -> dict[str, str]:
    return {"version": __version__}
