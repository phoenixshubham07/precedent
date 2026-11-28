"""Process-wide services: the data backend and the optional learned components."""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

from precedent.backend import Backend, from_env


@lru_cache(maxsize=1)
def backend() -> Backend:
    return from_env()


class LazyComponent:
    """Loads an optional component once, in whichever thread asks first.

    `get()` never blocks: it returns None until loading finishes (callers then use the
    deterministic path). `get(wait=True)` blocks, for batch tools. A failed load leaves the
    component unavailable and the product working without it."""

    def __init__(self, loader: Callable[[], Any]) -> None:
        self._loader = loader
        self._value: Any = None
        self._state = "unloaded"  # unloaded | loading | ready | unavailable
        self.error = ""
        self._lock = threading.Lock()
        self._done = threading.Event()

    def load(self) -> Any:
        with self._lock:
            if self._state != "unloaded":
                return self._value
            self._state = "loading"
        value, state = None, "unavailable"
        try:
            value = self._loader()
            state = "ready" if value is not None else "unavailable"
        except Exception as exc:  # recorded and reported on /ready; the product carries on
            value, state = None, "unavailable"
            self.error = f"{type(exc).__name__}: {exc}"[:300]
            logging.getLogger("precedent").warning("optional component failed: %s", self.error)
        with self._lock:
            self._value, self._state = value, state
        self._done.set()
        return value

    def get(self, wait: bool = False) -> Any:
        if wait:
            if self._state == "unloaded":
                self.load()
            self._done.wait()
        return self._value if self._state == "ready" else None

    @property
    def state(self) -> str:
        return f"{self._state} ({self.error})" if self.error else self._state


PARSER_MODEL_ENV = "PRECEDENT_PARSER_MODEL"
DEFAULT_PARSER_DIR = "models/parser-flan-t5-base"
VERIFIER_ENV = "PRECEDENT_VERIFIER_MODEL"  # HHEM directory, or "off"
DEFAULT_VERIFIER_DIR = "models/hf/hhem-2.1-open"


def _load_parser() -> Any:
    setting = os.environ.get(PARSER_MODEL_ENV, DEFAULT_PARSER_DIR)
    if setting.lower() == "off" or not Path(setting).is_dir():
        return None
    from precedent.ml.parser_model import T5Parser

    return T5Parser(setting)


def _load_verifier() -> Any:
    setting = os.environ.get(VERIFIER_ENV, DEFAULT_VERIFIER_DIR)
    if setting.lower() == "off" or not Path(setting).is_dir():
        return None
    from precedent.ml.verify import Verifier

    return Verifier(setting)


_parser = LazyComponent(_load_parser)
_verifier = LazyComponent(_load_verifier)


def load_question_parser() -> Any:
    return _parser.load()


def question_parser(wait: bool = False) -> Any:
    """The parser if loaded, else None (callers use the rules). Requests never block."""
    return _parser.get(wait)


def parser_status() -> str:
    return _parser.state


def answer_verifier(wait: bool = False) -> Any:
    return _verifier.get(wait)


def load_answer_verifier() -> Any:
    return _verifier.load()


def verifier_status() -> str:
    return _verifier.state
