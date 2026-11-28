"""Process-wide backend, chosen once from the environment."""

from __future__ import annotations

from functools import lru_cache

from precedent.backend import Backend, from_env


@lru_cache(maxsize=1)
def backend() -> Backend:
    return from_env()
