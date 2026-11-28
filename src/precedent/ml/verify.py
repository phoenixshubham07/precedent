"""Verified answer rewriting.

A local LLM may rewrite the composed answer into friendlier prose. Before the rewrite is shown,
every sentence is scored against the evidence (the composed answer plus the cited records, all
of which the viewer may read) by Vectara's HHEM-2.1, a FLAN-T5-based model trained to detect
unsupported claims. One unsupported sentence and the rewrite is discarded: the user gets the
composed, cited answer instead.

HHEM is loaded without `trust_remote_code`. Its published code is a thin wrapper around a T5
token classifier; we rebuild that classifier from the local FLAN-T5-base config and load the
published weights into it, so no code from a model repository is executed.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HHEM_PROMPT = (
    "<pad> Determine if the hypothesis is true given the premise?\n\n"
    "Premise: {premise}\n\nHypothesis: {hypothesis}"
)
DEFAULT_HHEM_DIR = Path("models/hf/hhem-2.1-open")
DEFAULT_FOUNDATION_DIR = Path("models/hf/flan-t5-base")
THRESHOLD = 0.5
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")


class Verifier:
    def __init__(
        self,
        hhem_dir: Path | str = DEFAULT_HHEM_DIR,
        foundation_dir: Path | str = DEFAULT_FOUNDATION_DIR,
        device: str | None = None,
    ) -> None:
        import torch
        from safetensors.torch import load_file
        from transformers import AutoConfig, AutoTokenizer, T5ForTokenClassification

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        config = AutoConfig.from_pretrained(str(foundation_dir))
        config.num_labels = 2
        model = T5ForTokenClassification(config)
        weights = {
            k.removeprefix("t5."): v
            for k, v in load_file(str(Path(hhem_dir) / "model.safetensors")).items()
        }
        missing, unexpected = model.load_state_dict(weights, strict=False)
        # The only key the checkpoint omits is the input embedding tied to `shared`.
        if unexpected or set(missing) - {"transformer.encoder.embed_tokens.weight"}:
            raise RuntimeError(f"HHEM weights do not match: {missing=} {unexpected=}")
        model.tie_weights()
        self.model = model.to(self.device).eval()
        self.tok = AutoTokenizer.from_pretrained(str(foundation_dir))

    def scores(self, premise: str, hypotheses: list[str]) -> list[float]:
        """Probability that each hypothesis is supported by the premise."""
        if not hypotheses:
            return []
        prompts = [HHEM_PROMPT.format(premise=premise, hypothesis=h) for h in hypotheses]
        enc = self.tok(
            prompts, return_tensors="pt", padding=True, truncation=True, max_length=1024
        ).to(self.device)
        with self.torch.inference_mode():
            logits = self.model(**enc).logits[:, 0, :]
        return self.torch.softmax(logits, dim=-1)[:, 1].tolist()


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE.split(text.strip()) if s.strip()]


@dataclass
class VerifiedRewrite:
    text: str  # what the user sees: the rewrite if verified, else the composed answer
    verified: bool
    rewrite: str
    checks: list[dict[str, Any]] = field(default_factory=list)
    reason: str = ""


REWRITE_PROMPT = """Rewrite the ANSWER below for an employee, in plain friendly English.
Rules: use only facts stated in the ANSWER; keep every value, date and record ID exactly;
do not add advice, opinions or new facts; at most four sentences. Reply with the rewrite only.
{value_rule}
ANSWER:
{answer}
/no_think"""


def llm_rewrite(
    answer: str,
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen3:4b",
    timeout: float = 120,
    approved_value: str | None = None,
) -> str:
    value_rule = (
        f'The approved value is "{approved_value}": write it exactly like that.\n'
        if approved_value
        else ""
    )
    prompt = REWRITE_PROMPT.format(answer=answer, value_rule=value_rule)
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "think": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0.2, "seed": 1},
        }
    ).encode()
    req = urllib.request.Request(
        f"{ollama_url}/api/chat", data=body, headers={"content-type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        text = json.loads(resp.read())["message"]["content"]
    return strip_reasoning(text)


def strip_reasoning(text: str) -> str:
    """Remove a reasoning trace some models emit even when asked not to; the opening
    <think> tag is sometimes missing, so cut everything up to the last </think>."""
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    return re.sub(r"<think>.*", "", text, flags=re.DOTALL).strip()


NEGATION = re.compile(
    r"\b(not|never|unapproved|un-approved|outdated|old|previous|previously|earlier|replaced|"
    r"replacing|superseded|instead of|rather than|no longer|was rejected|rejected|stale|"
    r"changed from|switched from|moved from|used to|formerly|before)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Facts:
    """What the ledger says, for the deterministic fact lock."""

    approved: str | None  # the value in force; None when nothing is approved
    not_current: tuple[str, ...] = ()  # alternatives, stale and superseded values


def fact_lock(sentence_list: list[str], facts: Facts) -> list[str]:
    """Deterministic checks a learned verifier cannot be trusted with.

    NLI-style models score "The window is Friday 20:00" as supported when the evidence says
    "Friday 20:00 was not approved": the value is *mentioned*, not *asserted*. So: the approved
    value must appear, and any other value may appear only in a sentence marking it as not
    approved or replaced."""
    problems = []
    text = _canon(" ".join(sentence_list))
    if facts.approved and _canon(facts.approved) not in text:
        problems.append(f"approved value '{facts.approved}' is missing")
    for s in sentence_list:
        low = _canon(s)
        for v in facts.not_current:
            if v and _canon(v) in low and not NEGATION.search(s):
                problems.append(f"'{v}' is stated as if current: {s!r}")
    return problems


_FILLER = {"at", "on", "the", "a", "an"}


def _canon(text: str) -> str:
    """Lowercase words and numbers without punctuation or filler words, so that
    "Tuesday at 10:00" and "Tuesday 10:00" compare equal; nothing else is relaxed."""
    words = re.findall(r"[a-z0-9]+", text.casefold())
    return " " + " ".join(w for w in words if w not in _FILLER) + " "


def verify_rewrite(
    composed: str,
    evidence: list[str],
    rewrite: str,
    verifier: Verifier,
    facts: Facts | None = None,
    threshold: float = THRESHOLD,
) -> VerifiedRewrite:
    """Accept `rewrite` only if every sentence is supported by the composed answer and the
    cited records (HHEM) and it passes the fact lock. Otherwise return the composed answer."""
    parts = sentences(rewrite)
    if not parts:
        return VerifiedRewrite(composed, False, rewrite, [], "empty rewrite")
    premise = "\n".join([composed, *evidence])
    scores = verifier.scores(premise, parts)
    checks = [
        {"sentence": s, "support": round(p, 3), "supported": p >= threshold}
        for s, p in zip(parts, scores, strict=True)
    ]
    failed = [c for c in checks if not c["supported"]]
    locked = fact_lock(parts, facts) if facts else []
    if failed or locked:
        reasons = [f"{len(failed)} sentence(s) not supported by the sources"] if failed else []
        return VerifiedRewrite(composed, False, rewrite, checks, "; ".join(reasons + locked))
    return VerifiedRewrite(rewrite, True, rewrite, checks, "every sentence supported")


def facts_from_state(state: Any) -> Facts:
    others = [m.value for m in [*state.alternatives, *state.stale, *state.proposals]]
    others += [h.value for h in state.history if h.superseded_by]
    current = state.current.value if state.current else None
    return Facts(current, tuple(sorted({v for v in others if v and v != current})))
