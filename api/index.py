"""Vercel entry point: the whole product (web UI + /api/v1) as one Python function.

Hosted without a database or models: the released workbook is read into memory (access rules
are enforced in the application, the same code the red-team suite tests on both backends),
questions are read by the rules, and the verified rewrite is withheld with a reason. The full
stack (PostgreSQL row-level security, FLAN-T5, HHEM-2.1, Qwen3) runs locally: scripts/demo.ps1.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("PRECEDENT_DATASET", str(ROOT / "data" / "raw" / "PS01_Missing_Context.xlsx"))
os.environ.setdefault("PRECEDENT_PARSER_MODEL", "off")
os.environ.setdefault("PRECEDENT_VERIFIER_MODEL", "off")
os.environ.setdefault("PRECEDENT_OLLAMA_URL", "http://127.0.0.1:9")  # no LLM: fail fast

from precedent.api import app  # noqa: E402

__all__ = ["app"]
