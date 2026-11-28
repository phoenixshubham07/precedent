"""Training and evaluation data for the FLAN-T5 question parser.

Task: question text -> "project=<name>; attribute=<attr>; date=<ISO or none>; intent=<intent>".

Data is built from *templates* with placeholders, instantiated over projects, attribute
phrasings, date phrasings and typos:

- Seed templates are written by hand.
- More templates are generated once by a local LLM (Qwen3 via Ollama) under a JSON schema,
  validated, and stored in `data/processed/parser_templates.json`, so training data is
  reproducible without the LLM.

Evaluation is designed to measure generalisation, not memorisation. The test split uses
**templates never seen in training** and **projects never seen in training** (P015-P020,
which the practice queries never mention and the jury may well ask about).
"""

from __future__ import annotations

import json
import random
import re
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

TEMPLATES_PATH = Path("data/processed/parser_templates.json")
INTENTS = ("current", "why", "history", "as_of")

# Hand-written seeds. Placeholders: {project}, {attribute}, {date} (as_of intent only).
SEED_TEMPLATES: dict[str, list[str]] = {
    "current": [
        "What is the current approved {attribute} for {project}?",
        "what's the {attribute} for {project} right now",
        "{project}: which {attribute} did we finally agree on?",
        "Tell me the approved {attribute} of {project}.",
        "For {project}, what {attribute} are we using now?",
        "{attribute} for {project}?",
    ],
    "why": [
        "What is the current approved {attribute} for {project}, and why did it change?",
        "Why was the {attribute} for {project} changed?",
        "what was the reason behind the {attribute} change on {project}",
        "Explain the decision on {attribute} for {project}.",
    ],
    "history": [
        "How has the {attribute} for {project} changed over time?",
        "Show me the history of the {attribute} decision on {project}.",
        "what did {project} use for {attribute} before the latest revision?",
    ],
    "as_of": [
        "What was the approved {attribute} for {project} on {date}?",
        "As of {date}, what {attribute} had {project} agreed?",
        "on {date} what was {project}'s {attribute}",
        "Back on {date}, which {attribute} applied to {project}?",
    ],
}

# Ways people refer to each attribute. The first entry is the canonical name.
ATTRIBUTE_PHRASES: dict[str, list[str]] = {
    "release window": [
        "release window",
        "release slot",
        "launch window",
        "deployment window",
        "go-live window",
    ],
    "retention period": [
        "retention period",
        "data retention",
        "retention window",
        "how long data is kept",
    ],
    "review requirement": [
        "review requirement",
        "number of reviewers",
        "review rule",
        "approval reviewers needed",
    ],
    "retry limit": ["retry limit", "max retries", "retry count", "number of retries allowed"],
    "support coverage": ["support coverage", "support hours", "support window", "on-call coverage"],
    "pilot size": ["pilot size", "pilot scope", "number of pilot accounts", "pilot account count"],
    "approval owner": ["approval owner", "who approves", "approver", "sign-off owner"],
    "export format": [
        "export format",
        "file format for exports",
        "export file type",
        "export type",
    ],
    "rollout region": [
        "rollout region",
        "launch region",
        "deployment region",
        "region for rollout",
    ],
    "fallback policy": [
        "fallback policy",
        "fallback behaviour",
        "failure fallback",
        "degradation policy",
    ],
}


@dataclass(frozen=True)
class Example:
    source: str
    target: str
    template: str
    project_id: str
    intent: str


def target_string(project: str, attribute: str, date: str | None, intent: str) -> str:
    return f"project={project}; attribute={attribute}; date={date or 'none'}; intent={intent}"


def parse_target(text: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {"project": None, "attribute": None, "date": None, "intent": None}
    for part in text.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if k in out:
                out[k] = None if v in {"", "none"} else v
    return out


# --- surface forms ---------------------------------------------------------------------


def date_phrases(dt: datetime, rng: random.Random) -> tuple[str, str]:
    """(phrase in the question, normalized ISO target). Day-first numerals, as used in India."""
    day = dt.day
    suffix = "th" if 11 <= day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    forms = [
        (dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m-%d")),
        (f"{day} {dt:%B %Y}", dt.strftime("%Y-%m-%d")),
        (f"{dt:%B} {day}, {dt:%Y}", dt.strftime("%Y-%m-%d")),
        (f"{day}{suffix} {dt:%B}", dt.strftime("%Y-%m-%d")),
        (f"{dt:%d/%m/%Y}", dt.strftime("%Y-%m-%d")),
        (f"{day} {dt:%b}", dt.strftime("%Y-%m-%d")),
        (f"{dt:%Y-%m-%d} {dt:%H:%M}", dt.strftime("%Y-%m-%dT%H:%M")),
        (f"{day} {dt:%b %Y} at {dt:%H:%M}", dt.strftime("%Y-%m-%dT%H:%M")),
    ]
    return rng.choice(forms)


def typo(word: str, rng: random.Random) -> str:
    if len(word) < 5:
        return word
    i = rng.randrange(1, len(word) - 2)
    op = rng.choice(["swap", "drop", "double"])
    if op == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2 :]
    if op == "drop":
        return word[:i] + word[i + 1 :]
    return word[:i] + word[i] + word[i:]


def project_phrase(pid: str, name: str, rng: random.Random) -> str:
    r = rng.random()
    if r < 0.45:
        return name
    if r < 0.60:
        return name.lower()
    if r < 0.70:
        return pid
    if r < 0.82:
        return name.split()[0]  # first words are unique across projects
    words = name.split()
    k = rng.randrange(len(words))
    words[k] = typo(words[k], rng)
    return " ".join(words)


# --- template generation with a local LLM ----------------------------------------------

TEMPLATE_SCHEMA = {
    "type": "object",
    "properties": {"templates": {"type": "array", "items": {"type": "string"}}},
    "required": ["templates"],
}

PROMPTS = {
    "current": "asking what the currently approved value of a decision is",
    "why": "asking what the approved value is and why it was changed",
    "history": "asking how a decision changed over time or what it was before",
    "as_of": "asking what the approved value was at a specific past date",
}


def generate_templates(
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen3:4b",
    per_intent: int = 25,
    seed: int = 7,
) -> dict[str, list[str]]:
    """Ask a local LLM for varied question templates; keep only valid ones."""
    out: dict[str, list[str]] = {}
    for intent, description in PROMPTS.items():
        placeholders = (
            "{project}, {attribute} and {date}"
            if intent == "as_of"
            else "{project} and {attribute}"
        )
        prompt = (
            f"Write {per_intent} different questions an employee might type into an internal "
            f"knowledge tool, {description}. Use the literal placeholders {placeholders} exactly "
            "once each. Vary tone (formal, casual, terse, typo-prone), length and word order. "
            "Do not invent other placeholders. Return JSON with key 'templates'. /no_think"
        )
        body = json.dumps(
            {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "format": TEMPLATE_SCHEMA,
                "options": {"temperature": 0.9, "seed": seed},
            }
        ).encode()
        req = urllib.request.Request(
            f"{ollama_url}/api/generate", data=body, headers={"content-type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=600) as resp:
            raw = json.loads(resp.read())["response"]
        candidates = json.loads(raw).get("templates", [])
        out[intent] = [t for t in (c.strip() for c in candidates) if valid_template(t, intent)]
    return out


def valid_template(t: str, intent: str) -> bool:
    found = set(re.findall(r"\{(\w+)\}", t))
    required = {"project", "attribute"} | ({"date"} if intent == "as_of" else set())
    return found == required and all(t.count("{" + p + "}") == 1 for p in found) and len(t) < 200


def load_templates(path: Path = TEMPLATES_PATH) -> dict[str, list[str]]:
    generated = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return {i: list(dict.fromkeys(SEED_TEMPLATES[i] + generated.get(i, []))) for i in INTENTS}


# --- dataset ---------------------------------------------------------------------------

TEST_PROJECTS = {"P015", "P016", "P017", "P018", "P019", "P020"}

# Names that exist only in training. Pairing them, and real names, with *any* attribute breaks
# the shortcut "attribute X means project Y": the model has to read the name in the question.
_SYN_FIRST = [
    "Falcon",
    "Granite",
    "Lotus",
    "Meadow",
    "Nimbus",
    "Onyx",
    "Prism",
    "Quill",
    "Raven",
    "Saffron",
    "Talon",
    "Umber",
    "Vesper",
    "Willow",
    "Yarrow",
    "Zephyr",
    "Aspen",
    "Birch",
    "Comet",
    "Dune",
    "Echo",
    "Flint",
    "Garnet",
    "Hazel",
    "Iris",
    "Jade",
    "Kestrel",
    "Lark",
    "Maple",
    "Opal",
]
_SYN_SECOND = [
    "ledger",
    "portal",
    "gateway",
    "sync",
    "vault",
    "search",
    "billing",
    "checkout",
    "insights",
    "alerts",
    "console",
    "pipeline",
    "scheduler",
    "export",
    "mobile",
    "access",
    "reporting",
    "inventory",
    "onboarding",
    "delivery",
]


def synthetic_projects(real: dict[str, str], n: int = 120, seed: int = 5) -> dict[str, str]:
    rng = random.Random(seed)
    real_names = {v.casefold() for v in real.values()}
    real_first = {v.split()[0].casefold() for v in real.values()}
    used_ids = set(real)
    out: dict[str, str] = {}
    while len(out) < n:
        first = rng.choice(_SYN_FIRST)
        name = f"{first} {rng.choice(_SYN_SECOND)}"
        if first.casefold() in real_first or name.casefold() in real_names:
            continue
        pid = f"P{rng.randrange(100, 999)}"
        if pid in used_ids or name in out.values():
            continue
        used_ids.add(pid)
        out[pid] = name
    return out


def build_dataset(
    projects: dict[str, str],
    project_attribute: dict[str, str],
    templates: dict[str, list[str]],
    per_template: int = 12,
    test_template_share: float = 0.3,
    seed: int = 13,
) -> dict[str, list[Example]]:
    """Split by template *and* project: test examples use unseen templates on unseen
    projects; validation uses seen templates on unseen projects.

    The model is trained as an *extractor*: the project target is the name exactly as written
    in the question (typos, lowercase, IDs, first word only), and deterministic code resolves
    it to a real project. Training pairs names with random attributes and mixes in synthetic
    names, so the project cannot be guessed from the attribute."""
    rng = random.Random(seed)
    split_templates: dict[str, set[str]] = {}
    for intent, ts in templates.items():
        shuffled = ts[:]
        rng.shuffle(shuffled)
        k = max(1, round(len(shuffled) * test_template_share))
        split_templates[intent] = set(shuffled[:k])

    train_pids = sorted(p for p in projects if p not in TEST_PROJECTS)
    test_pids = sorted(p for p in projects if p in TEST_PROJECTS)
    synthetic = synthetic_projects(projects)
    all_attributes = sorted(set(project_attribute.values()))
    base = datetime(2026, 8, 1, 9, 0)

    def make(template: str, intent: str, pid: str, name: str, attr: str, label: str) -> Example:
        attr_text = rng.choice(ATTRIBUTE_PHRASES.get(attr, [attr]))
        date_text, date_norm = None, None
        if "{date}" in template:
            dt = base + timedelta(days=rng.randrange(0, 90), hours=rng.randrange(0, 10))
            date_text, date_norm = date_phrases(dt, rng)
        span = project_phrase(pid, name, rng)
        q = template.format(project=span, attribute=attr_text, date=date_text)
        if rng.random() < 0.3:
            q, span = q.lower(), span.lower()
        return Example(q, target_string(span, attr, date_norm, intent), template, label, intent)

    def train_example(template: str, intent: str) -> Example:
        if rng.random() < 0.5:
            pid = rng.choice(train_pids)
            name, label = projects[pid], pid
        else:
            pid = rng.choice(sorted(synthetic))
            name, label = synthetic[pid], "-"
        return make(template, intent, pid, name, rng.choice(all_attributes), label)

    def eval_example(template: str, intent: str) -> Example:
        pid = rng.choice(test_pids)
        return make(template, intent, pid, projects[pid], project_attribute[pid], pid)

    splits: dict[str, list[Example]] = {"train": [], "validation": [], "test": []}
    for intent, ts in templates.items():
        for t in ts:
            held_out = t in split_templates[intent]
            for _ in range(per_template):
                if held_out:
                    splits["test"].append(eval_example(t, intent))
                else:
                    splits["train"].append(train_example(t, intent))
                    if rng.random() < 0.15:
                        splits["validation"].append(eval_example(t, intent))
    # Questions about no known project teach the model to say so.
    for _ in range(len(splits["train"]) // 25):
        q = rng.choice(
            [
                "What is the weather today?",
                "who is the CEO",
                "show me everything",
                "what changed last week?",
                "How do I reset my password?",
            ]
        )
        splits["train"].append(
            Example(q, target_string("none", "none", None, "current"), "-", "-", "current")
        )
    for s in splits.values():
        rng.shuffle(s)
    return splits


def save_dataset(splits: dict[str, list[Example]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in splits.items():
        with (out_dir / f"parser_{name}.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
            for ex in rows:
                fh.write(json.dumps(asdict(ex)) + "\n")


def load_split(path: Path) -> list[Example]:
    with path.open(encoding="utf-8") as fh:
        return [Example(**json.loads(line)) for line in fh if line.strip()]
