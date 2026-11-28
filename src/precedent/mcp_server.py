"""MCP server: Precedent as a tool for AI agents.

An AI coding or support agent that can look up "what did we decide, and why" before it acts
is useful, and also a new way for restricted information to leak. So:

- **The role is fixed at startup** (`PRECEDENT_MCP_ROLE`), set by whoever deploys the
  agent. No tool takes a role argument, so an agent cannot talk its way into more access,
  whatever its prompt says.
- **The default is the least-privileged role** (External, which can read nothing). An
  unconfigured server reveals nothing.
- Every result states the role it was produced for.

Run over stdio:  PRECEDENT_MCP_ROLE=Staff precedent mcp
In a container:  docker run -i --rm -e PRECEDENT_MCP_ROLE=Staff <image> precedent mcp
"""

from __future__ import annotations

import os
import threading
from datetime import datetime
from typing import Any

from mcp.server.mcpserver import MCPServer

from precedent import __version__, service
from precedent.answer import ask
from precedent.data import parse_timestamp
from precedent.handover import UnknownPersonError, build_handover
from precedent.insights import catch_up, drift, evidence_profile
from precedent.search import search
from precedent.serialize import (
    answer_dict,
    catch_up_dict,
    drift_list,
    evidence_dict,
    handover_dict,
    record_dict,
    search_dict,
    state_dict,
)

ROLE_ENV = "PRECEDENT_MCP_ROLE"
DEFAULT_ROLE = "External"

mcp = MCPServer(
    "precedent",
    version=__version__,
    instructions=(
        "Organizational memory. Use these tools to find the approved decision on a project, "
        "as of a point in time, with the reason it changed and the records that prove it. "
        "Values listed as 'alternatives' or 'stale' were never approved or are outdated: do "
        "not act on them. Access is fixed by the server; refusals are final."
    ),
)


def agent_role() -> str:
    """The configured role, validated against the access policy."""
    corpus, _ = service.backend().view(DEFAULT_ROLE)
    return corpus.policy.role(os.environ.get(ROLE_ENV, DEFAULT_ROLE))


def _as_of(value: str | None) -> datetime:
    return parse_timestamp(value, "as_of") if value else datetime.now()


@mcp.tool()
def ask_decision(question: str, as_of: str | None = None) -> dict[str, Any]:
    """Answer a question about a project decision: the approved value, why it changed,
    and the source records. `as_of` is an optional ISO timestamp; default is now."""
    role = agent_role()
    corpus, ledger = service.backend().view(role)
    a = ask(question, corpus, ledger, role, _as_of(as_of), model=service.question_parser())
    return {"viewed_as": role, **answer_dict(a)}


@mcp.tool()
def list_projects() -> dict[str, Any]:
    """Projects, and the decision topics of those this agent may open."""
    role = agent_role()
    corpus, ledger = service.backend().view(role)
    return {
        "viewed_as": role,
        "projects": [
            {
                "project_id": pid,
                "name": name,
                "accessible": corpus.can_open_project(role, pid),
                "attributes": ledger.attributes.get(pid, [])
                if corpus.can_open_project(role, pid)
                else [],
            }
            for pid, name in sorted(corpus.projects.items())
        ],
    }


@mcp.tool()
def decision_state(project_id: str, as_of: str | None = None) -> dict[str, Any]:
    """Full decision state of one project at a point in time: value, rationale, sources,
    superseded history, unapproved alternatives, stale values and open items. Also the
    evidence profile (every record stating a value, ranked against the decision in force)
    and drift (records written after a change that still contradict it)."""
    role = agent_role()
    _, ledger = service.backend().view(role)
    state = ledger.resolve(project_id, _as_of(as_of), role)
    return {
        "viewed_as": role,
        **state_dict(state),
        "evidence": evidence_dict(evidence_profile(ledger, state)),
        "drift": drift_list(drift(ledger, state)),
    }


@mcp.tool()
def catch_up_since(since: str, until: str | None = None) -> dict[str, Any]:
    """What changed in every decision this agent may see between `since` and `until`
    (ISO timestamps; `until` defaults to now): new and changed decisions with reasons,
    who is still repeating old values, and questions raised meanwhile."""
    role = agent_role()
    _, ledger = service.backend().view(role)
    start, end = parse_timestamp(since, "since"), _as_of(until)
    if end < start:
        return {"viewed_as": role, "error": "`until` must not be earlier than `since`"}
    return {"viewed_as": role, **catch_up_dict(catch_up(ledger, role, start, end))}


@mcp.tool()
def search_records(query: str, as_of: str | None = None, limit: int = 10) -> dict[str, Any]:
    """Keyword search over the records this agent may read. Each hit is labelled with its
    standing against the decision in force (in_force, agrees, superseded, outdated,
    unapproved, ...); rely only on in_force and agrees. The decisions the hits are about are
    included."""
    role = agent_role()
    corpus, ledger = service.backend().view(role)
    result = search(ledger, query, role, _as_of(as_of), max(1, min(limit, 50)))
    return {"viewed_as": role, **search_dict(result, corpus)}


@mcp.tool()
def get_record(record_id: str) -> dict[str, Any]:
    """The text and metadata of one source record, if this agent may read it."""
    role = agent_role()
    corpus, _ = service.backend().view(role)
    rec = corpus.records.get(record_id)
    if rec is None or not corpus.policy.can_see(role, rec.visibility):
        return {"viewed_as": role, "error": "record not found"}
    return {"viewed_as": role, **record_dict(corpus, record_id)}


@mcp.tool()
def handover_pack(person_id: str, as_of: str | None = None) -> dict[str, Any]:
    """Briefing on what a departing employee leaves behind: their decisions (in force or
    superseded), open tasks, questions with their answers, never-approved ideas, outdated
    values they repeated, and projects where they authored every approved decision."""
    role = agent_role()
    corpus, ledger = service.backend().view(role)
    try:
        pack = build_handover(corpus, ledger, person_id, role, _as_of(as_of))
    except UnknownPersonError as exc:
        return {"viewed_as": role, "error": str(exc)}
    return {"viewed_as": role, **handover_dict(pack)}


def main() -> None:
    agent_role()  # fail at startup, not on first call, if the role is misconfigured
    threading.Thread(target=service.load_question_parser, daemon=True).start()
    mcp.run()
