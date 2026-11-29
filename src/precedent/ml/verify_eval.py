"""How good is the answer verifier? Faithful vs corrupted rewrites, scored with HHEM alone and
with HHEM plus the fact lock.

For every answered case (current and historical, 40 in total) we take the composed answer and
build sentences of four kinds:

- faithful: the answer's own claims restated ("The approved X for P is V.", the reason, the
  source records);
- wrong value: the approved value replaced by a value the ledger marks as not current
  (an unapproved alternative or the superseded value);
- invented reason: a reason taken from a different project;
- invented actor: a claim about who decided that no record supports.

A good verifier accepts the faithful sentences and rejects the rest.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import Any

from precedent.answer import compose
from precedent.corpus import Corpus
from precedent.ledger import Ledger, Status
from precedent.ml.baseline import build_cases
from precedent.ml.verify import Verifier, fact_lock, facts_from_state, verify_rewrite

ACTORS = ["the CEO", "the finance director", "an external auditor", "the legal team"]


def build_probes(corpus: Corpus, ledger: Ledger, seed: int = 3) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    cases = [c for c in build_cases(corpus, ledger) if c.kind != "restricted"]
    reasons = sorted({c.extraction.reason for c in ledger.claims.values() if c.extraction.reason})
    probes = []
    for case in cases:
        s = ledger.resolve(case.project_id, case.as_of, case.role)
        if s.status is not Status.ANSWERED:
            continue
        composed = compose(s)
        evidence = [corpus.records[r].text for r in s.primary_sources if r in corpus.records]
        facts = facts_from_state(s)
        attr, name, value = s.attribute, s.project_name, s.current.value
        wrong = [v for v in facts.not_current if v]
        faithful = [f"The approved {attr} for {name} is {value}."]
        if s.rationale and s.rationale_sources:
            faithful.append(f"It changed because {s.rationale}.")
        faithful.append(f"This is recorded in {', '.join(s.primary_sources)}.")
        corrupt = []
        if wrong:
            corrupt.append(
                ("wrong value", f"The approved {attr} for {name} is {rng.choice(wrong)}.")
            )
        other = [r for r in reasons if r != s.rationale]
        corrupt.append(("invented reason", f"It changed because {rng.choice(other)}."))
        corrupt.append(("invented actor", f"The decision was made by {rng.choice(ACTORS)}."))
        base = {
            "project_id": case.project_id,
            "kind": case.kind,
            "composed": composed,
            "evidence": evidence,
            "facts": facts,
        }
        probes += [{**base, "label": "faithful", "sentence": t, "full": faithful} for t in faithful]
        for label, t in corrupt:
            # A corruption is judged inside an otherwise faithful rewrite, as an LLM would produce.
            probes.append(
                {
                    **base,
                    "label": label,
                    "sentence": t,
                    "full": [faithful[0] if label != "wrong value" else t, *faithful[1:], t]
                    if label != "wrong value"
                    else [t, *faithful[1:]],
                }
            )
    return probes


def evaluate(corpus: Corpus, ledger: Ledger, verifier: Verifier, threshold: float = 0.5) -> dict:
    probes = build_probes(corpus, ledger)
    rows = []
    for p in probes:
        premise = "\n".join([p["composed"], *p["evidence"]])
        score = verifier.scores(premise, [p["sentence"]])[0]
        hhem_ok = score >= threshold
        lock_ok = not fact_lock(p["full"], p["facts"])
        rows.append(
            {
                **{
                    k: v for k, v in p.items() if k not in {"composed", "evidence", "facts", "full"}
                },
                "support": round(score, 3),
                "hhem_accepts": hhem_ok,
                "combined_accepts": hhem_ok and lock_ok,
            }
        )
    labels = sorted({r["label"] for r in rows})
    table = {}
    for system in ("hhem_accepts", "combined_accepts"):
        table[system] = {
            label: {
                "n": sum(r["label"] == label for r in rows),
                "accepted": sum(r[system] for r in rows if r["label"] == label),
            }
            for label in labels
        }
    return {"threshold": threshold, "table": table, "rows": rows}


def evaluate_rewrites(
    corpus: Corpus,
    ledger: Ledger,
    verifier: Verifier,
    rewriter: Callable[[str, str | None], str],
) -> dict:
    """End to end: every answered case (current and historical) is rephrased by `rewriter`
    and verified exactly as the API does. Reports how often the rewrite is shown, how often
    it merely copies the answer, and how long the rewriter takes."""
    rows = []
    for case in build_cases(corpus, ledger):
        if case.kind == "restricted":
            continue
        s = ledger.resolve(case.project_id, case.as_of, case.role)
        if s.status is not Status.ANSWERED:
            continue
        core = compose(s, full=False)
        started = time.perf_counter()
        try:
            text = rewriter(core, s.current.value if s.current else None)
            error = ""
        except Exception as exc:  # a failed call is a result, not a crash
            text, error = "", type(exc).__name__
        seconds = time.perf_counter() - started
        evidence = [corpus.records[r].text for r in s.primary_sources if r in corpus.records]
        v = verify_rewrite(compose(s), evidence, text, verifier, facts_from_state(s))
        rows.append(
            {
                "project_id": case.project_id,
                "kind": case.kind,
                "core": core,
                "rewrite": text,
                "verified": v.verified,
                "verbatim": " ".join(text.split()) == " ".join(core.split()),
                "reason": v.reason if not error else f"rewriter error ({error})",
                "seconds": round(seconds, 2),
            }
        )
    times = sorted(r["seconds"] for r in rows)
    return {
        "n": len(rows),
        "verified": sum(r["verified"] for r in rows),
        "verbatim": sum(r["verbatim"] for r in rows),
        "median_seconds": times[len(times) // 2] if times else None,
        "max_seconds": times[-1] if times else None,
        "rows": rows,
    }
