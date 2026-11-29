"""Pre-demo check: walk the live demo script against a running server and report each step.

Every check is something the demo shows on screen (docs/demo.md), asserted on the API that
serves the UI. A failed check names what to fix before recording or presenting; a warning is
a demo step that would still work, but not the way the script describes it.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

# (status, parsed JSON or text). `fetch(method, path, body)` with path including the query.
Fetch = Callable[[str, str, dict[str, Any] | None], tuple[int, Any]]

TYPO_QUESTION = "why did the launch window for atlas chekout change?"


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str
    fatal: bool = True  # False: a warning, the demo still runs

    @property
    def mark(self) -> str:
        return "PASS" if self.ok else ("FAIL" if self.fatal else "WARN")


def http_fetch(base_url: str, timeout: float = 90) -> Fetch:
    base = base_url.rstrip("/")

    def fetch(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            base + path, data=data, method=method, headers={"content-type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw, status = resp.read(), resp.status
        except urllib.error.HTTPError as exc:
            raw, status = exc.read(), exc.code
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw.decode("utf-8", "replace")

    return fetch


def _q(**params: str) -> str:
    return "?" + urllib.parse.urlencode(params)


def _state(fetch: Fetch, project: str, role: str, as_of: str | None = None) -> dict[str, Any]:
    params = {"role": role, **({"as_of": as_of} if as_of else {})}
    status, body = fetch("GET", f"/api/v1/projects/{project}/state" + _q(**params), None)
    return body if status == 200 and isinstance(body, dict) else {}


def run(fetch: Fetch, rewrite: bool = True) -> list[Check]:
    checks: list[Check] = []

    def add(name: str, ok: bool, detail: str, fatal: bool = True) -> None:
        checks.append(Check(name, bool(ok), detail, fatal))

    # 0. The server, the database and the models.
    try:
        status, ready = fetch("GET", "/ready", None)
    except OSError as exc:
        return [Check("server reachable", False, f"no server ({exc}); start it first")]
    ready = ready if isinstance(ready, dict) else {}
    add("server ready", status == 200 and ready.get("status") == "ready", f"/ready -> {status}")
    add(
        "PostgreSQL backend",
        ready.get("backend") == "postgres",
        f"backend is {ready.get('backend')!r}; the demo claims row-level security",
        fatal=False,
    )
    hidden = ready.get("rows_visible_without_role") or {}
    add(
        "no rows without a role",
        ready.get("backend") != "postgres" or (hidden and not any(hidden.values())),
        f"rows visible with no role set: {hidden or 'n/a'}",
    )
    for component in ("question_parser", "answer_verifier"):
        add(
            component.replace("_", " "),
            ready.get(component) == "ready",
            f"{ready.get(component)!r}; demo step 7 needs it (wait ~1 min after start)",
            fatal=False,
        )

    # 1. The ruling.
    s = _state(fetch, "P001", "Staff")
    add(
        "1 ruling: Atlas checkout",
        s.get("status") == "answered" and s.get("value") == "Tuesday 10:00",
        f"{s.get('value')!r} from {s.get('sources')}",
    )
    # 2. What a search would have shown.
    ev = s.get("evidence") or {}
    add(
        "2 evidence profile",
        ev.get("total") == 12 and ev.get("reliable") == 2,
        f"{ev.get('reliable')} of {ev.get('total')} records match the decision",
    )
    # 3. Still in circulation.
    authors = {d.get("author_id") for d in s.get("drift") or []}
    add("3 drift", len(authors) == 6, f"{len(authors)} people still contradict it")
    # 4. Time travel.
    before = _state(fetch, "P001", "Staff", "2026-08-06T12:00")
    earliest = _state(fetch, "P001", "Staff", "2026-08-04T12:00")
    add(
        "4 time travel",
        before.get("value") == "Friday 18:00" and earliest.get("status") == "no_approved_decision",
        f"6 Aug: {before.get('value')!r}; 4 Aug: {earliest.get('status')!r}",
    )
    # 5. Access control.
    denied = _state(fetch, "P005", "Staff")
    granted = _state(fetch, "P005", "Manager")
    leaked = [k for k in ("value", "rationale") if denied.get(k)] + (
        ["sources"] if denied.get("sources") else []
    )
    add(
        "5 restricted: Staff refused",
        denied.get("status") == "access_denied" and not leaked,
        f"{denied.get('status')!r}" + (f", leaked {leaked}" if leaked else ", nothing disclosed"),
    )
    add(
        "5 restricted: Manager answered",
        granted.get("status") == "answered",
        f"{granted.get('value')!r}",
    )
    # 6. Catch up.
    status, cu = fetch(
        "GET",
        "/api/v1/changes" + _q(role="Staff", since="2026-08-07T00:00", until="2026-08-12T00:00"),
        None,
    )
    cu = cu if isinstance(cu, dict) else {}
    add(
        "6 catch up",
        status == 200 and cu.get("not_visible") == 4 and len(cu.get("changes") or []) == 3,
        f"{len(cu.get('changes') or [])} changes, {cu.get('not_visible')} projects not visible",
    )
    # Search, also the fallback for questions it cannot read.
    status, sr = fetch(
        "GET", "/api/v1/search" + _q(role="Staff", q="friday 20:00 atlas checkout"), None
    )
    hits = (sr or {}).get("hits") or [] if isinstance(sr, dict) else []
    add(
        "search: labelled, no restricted hits",
        status == 200 and hits and all(h.get("project_id") != "P005" for h in hits),
        f"{len(hits)} hits, {sr.get('reliable') if isinstance(sr, dict) else '?'} reliable",
    )
    # 7. The typo question, and the verified rewrite.
    started = time.perf_counter()
    status, ans = fetch(
        "POST", "/api/v1/ask", {"question": TYPO_QUESTION, "role": "Staff", "rewrite": rewrite}
    )
    seconds = time.perf_counter() - started
    ans = ans if isinstance(ans, dict) else {}
    add(
        "7 typo question answered",
        status == 200 and (ans.get("parsed") or {}).get("project_id") == "P001",
        f"{ans.get('status')!r} for {(ans.get('parsed') or {}).get('project_id')!r}",
    )
    if rewrite:
        rw = ans.get("rewrite") or {}
        add(
            "7 verified rewrite",
            rw.get("verified") is True,
            f"{'shown' if rw.get('verified') else 'withheld: ' + str(rw.get('reason'))}"
            f" ({seconds:.1f} s)",
            fatal=False,
        )
    # 8. Handover, and the static assets the UI needs offline.
    status, _ = fetch("GET", "/api/v1/people/U001/handover" + _q(role="Manager"), None)
    add("8 handover pack", status == 200, f"/people/U001/handover -> {status}")
    status, deck = fetch("GET", "/deck.html", None)
    add("slides", status == 200 and "<section" in str(deck), f"/deck.html -> {status}")
    status, _ = fetch("GET", "/fonts/OFL-Source-Serif-4.txt", None)
    add("bundled fonts", status == 200, f"/fonts -> {status}")
    return checks


def report(checks: list[Check]) -> tuple[str, int]:
    width = max(len(c.name) for c in checks)
    lines = [f"  {c.mark}  {c.name:<{width}}  {c.detail}" for c in checks]
    failed = [c for c in checks if c.mark == "FAIL"]
    warned = [c for c in checks if c.mark == "WARN"]
    verdict = (
        "NOT READY: fix the FAIL lines"
        if failed
        else ("READY, with warnings" if warned else "READY: every demo step checks out")
    )
    lines.append(f"\n{verdict} ({len(checks) - len(failed) - len(warned)}/{len(checks)} pass)")
    return "\n".join(lines), 1 if failed else 0
