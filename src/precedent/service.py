"""Process-wide backend, chosen once from the environment."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from precedent.backend import Backend, from_env


@lru_cache(maxsize=1)
def backend() -> Backend:
    return from_env()


PARSER_MODEL_ENV = "PRECEDENT_PARSER_MODEL"


@lru_cache(maxsize=1)
def question_parser() -> Any:
    """The fine-tuned FLAN-T5 parser, if its weights and the ML extras are installed.
    Set PRECEDENT_PARSER_MODEL to a model directory, or "off" to disable."""
    setting = os.environ.get(PARSER_MODEL_ENV, "models/parser-flan-t5-base")
    if setting.lower() == "off" or not Path(setting).is_dir():
        return None
    try:
        from precedent.ml.parser_model import T5Parser

        return T5Parser(setting)
    except ImportError:  # ML extras not installed
        return None
