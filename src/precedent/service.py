"""Process-wide services: the data backend and the optional question parser."""

from __future__ import annotations

import os
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

from precedent.backend import Backend, from_env


@lru_cache(maxsize=1)
def backend() -> Backend:
    return from_env()


PARSER_MODEL_ENV = "PRECEDENT_PARSER_MODEL"
DEFAULT_PARSER_DIR = "models/parser-flan-t5-base"

_parser: Any = None
_parser_state = "unloaded"  # unloaded | loading | ready | unavailable
_parser_lock = threading.Lock()
_parser_ready = threading.Event()


def load_question_parser() -> Any:
    """Load the fine-tuned FLAN-T5 parser once. Safe to call from several threads: only the
    first call loads; the others return immediately. Set PRECEDENT_PARSER_MODEL to a model
    directory, or "off" to disable."""
    global _parser, _parser_state
    with _parser_lock:
        if _parser_state != "unloaded":
            return _parser
        _parser_state = "loading"
    loaded, state = None, "unavailable"
    setting = os.environ.get(PARSER_MODEL_ENV, DEFAULT_PARSER_DIR)
    if setting.lower() != "off" and Path(setting).is_dir():
        try:
            from precedent.ml.parser_model import T5Parser

            loaded, state = T5Parser(setting), "ready"
        except Exception:  # ML extras missing or weights unreadable: rules still work
            loaded, state = None, "unavailable"
    with _parser_lock:
        _parser, _parser_state = loaded, state
    _parser_ready.set()
    return loaded


def question_parser(wait: bool = False) -> Any:
    """The parser if it is loaded, else None (callers then use the rules).

    Requests never block on loading: the API starts the load in the background at startup.
    Batch tools (CLI, benchmark) pass `wait=True` to load it first."""
    if wait:
        if _parser_state == "unloaded":
            load_question_parser()
        _parser_ready.wait()
    return _parser if _parser_state == "ready" else None


def parser_status() -> str:
    return _parser_state
