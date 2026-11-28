"""What-if analysis: what to do about a blast radius.

Three outputs, all derived by re-running the rule engine, never by guessing:

- Mitigations: for each dependency inside the blast radius, apply one intervention and
  re-run the engine. Rank interventions by how much criticality-weighted exposure they
  remove.
- Rollout plan: an ordered, staged plan for shipping the change safely.
- Owners: which teams own exposed components, and how badly each is exposed.

Exposure weights are documented assumptions, not measurements (docs/architecture.md).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from aftershock.engine import ChangeAnalysis, Impact, analyze
from aftershock.graph import DependencyGraph
from aftershock.model import Edge, Risk, RuleConfig

RISK_WEIGHT: dict[Risk, float] = {Risk.HIGH: 1.0, Risk.DEGRADED: 0.5, Risk.UNCERTAIN: 0.25}
TIER_WEIGHT: dict[str, float] = {"Tier 0": 3.0, "Tier 1": 2.0, "Tier 2": 1.0}

# Cheaper interventions rank first when they remove equal exposure.
ACTION_COST = {"add_fallback": 1, "keep_old_contract": 2, "decouple": 3}


def tier_weight(graph: DependencyGraph, component_id: str) -> float:
    return TIER_WEIGHT.get(graph.components[component_id].criticality, 1.0)


def exposure(graph: DependencyGraph, analysis: ChangeAnalysis) -> float:
    """Sum over exposed components (excluding the root) of risk weight x tier weight."""
    return sum(
        RISK_WEIGHT[i.risk] * tier_weight(graph, i.component_id) for i in analysis.impacts if i.hops
    )


def is_incompatible(analysis: ChangeAnalysis) -> bool:
    return "incompatible" in analysis.change_type.casefold()


@dataclass(frozen=True)
class RiskChange:
    component_id: str
    before: Risk
    after: Risk | None  # None: no longer exposed


@dataclass(frozen=True)
class Mitigation:
    action: str  # add_fallback | keep_old_contract | decouple
    edge: Edge
    title: str
    rationale: str
    exposure_before: float
    exposure_after: float
    changes: tuple[RiskChange, ...]

    @property
    def reduction(self) -> float:
        return self.exposure_before - self.exposure_after

    @property
    def reduction_pct(self) -> float:
        return 100 * self.reduction / self.exposure_before if self.exposure_before else 0.0


def _label(graph: DependencyGraph, component_id: str) -> str:
    return f"{component_id} {graph.components[component_id].name}".strip()


def _candidates(
    graph: DependencyGraph, base: ChangeAnalysis
) -> list[tuple[str, Edge, Edge | None]]:
    """(action, original edge, replacement or None for removal) for edges carrying impact."""
    affected = {i.component_id for i in base.impacts if i.hops}
    involved = affected | {base.root}
    incompatible = is_incompatible(base)
    out: list[tuple[str, Edge, Edge | None]] = []
    for edge in sorted(graph.edges.values(), key=lambda e: e.edge_id):
        if edge.consumer not in affected or edge.provider not in involved:
            continue
        if edge.provider == base.root and edge.contract_type not in base.first_hop_contracts:
            continue
        if edge.risk is Risk.HIGH:
            out.append(("add_fallback", edge, dataclasses.replace(edge, strength="Soft")))
        if edge.provider == base.root and incompatible:
            out.append(("keep_old_contract", edge, None))
        else:
            out.append(("decouple", edge, None))
    return out


def _describe(graph: DependencyGraph, action: str, edge: Edge) -> tuple[str, str]:
    consumer, provider = _label(graph, edge.consumer), _label(graph, edge.provider)
    if action == "add_fallback":
        return (
            f"Add a timeout and fallback to {consumer}'s {edge.contract_type} call to {provider}",
            f"Turns hard dependency {edge.edge_id} into a soft one: {consumer} degrades "
            "instead of failing, and so do the components behind it.",
        )
    if action == "keep_old_contract":
        return (
            f"Keep serving the old {edge.contract_type} contract to {consumer} during migration",
            f"{consumer} keeps working on the old version while it migrates, so the change does "
            f"not reach it through {edge.edge_id}.",
        )
    return (
        f"Remove {consumer}'s runtime dependency on {provider}",
        f"Decouple {edge.edge_id} with a queue, a cache or a local default so a failure of "
        f"{provider} no longer propagates to {consumer}.",
    )


def mitigations(
    graph: DependencyGraph,
    component_id: str,
    change_type: str,
    config: RuleConfig | None = None,
    limit: int | None = 5,
) -> list[Mitigation]:
    config = config or RuleConfig()
    base = analyze(graph, component_id, change_type, config)
    before = exposure(graph, base)
    base_risk = {i.component_id: i.risk for i in base.impacts if i.hops}

    results = []
    for action, edge, replacement in _candidates(graph, base):
        trial = analyze(
            graph.with_edge(edge.edge_id, replacement), component_id, change_type, config
        )
        after = exposure(graph, trial)
        if after >= before:
            continue
        trial_risk = {i.component_id: i.risk for i in trial.impacts if i.hops}
        changes = tuple(
            RiskChange(c, r, trial_risk.get(c))
            for c, r in sorted(base_risk.items())
            if trial_risk.get(c) != r
        )
        title, rationale = _describe(graph, action, edge)
        results.append(Mitigation(action, edge, title, rationale, before, after, changes))

    results.sort(key=lambda m: (-m.reduction, ACTION_COST[m.action], m.edge.edge_id))
    return results[:limit] if limit is not None else results


# --- rollout plan -----------------------------------------------------------------------


@dataclass(frozen=True)
class RolloutStep:
    order: int
    phase: str
    action: str
    components: tuple[str, ...]


def _downstream(analysis: ChangeAnalysis, component_id: str) -> list[str]:
    """Exposed components whose justifying path passes through `component_id`."""
    return sorted(
        i.component_id
        for i in analysis.impacts
        if any(e.provider == component_id for e in i.path[1:])
    )


def rollout_plan(graph: DependencyGraph, analysis: ChangeAnalysis) -> list[RolloutStep]:
    root = _label(graph, analysis.root)
    exposed = [i for i in analysis.impacts if i.hops]
    if not exposed:
        return [
            RolloutStep(
                1,
                "Ship",
                f"No recorded consumer of {root} is exposed to this change. Deploy normally and "
                "monitor; the dependency list may be incomplete.",
                (),
            )
        ]

    direct: list[Impact] = [i for i in exposed if i.direct]
    # Least critical and smallest downstream first: canary where a failure costs least.
    direct.sort(
        key=lambda i: (
            tier_weight(graph, i.component_id),
            len(_downstream(analysis, i.component_id)),
            i.component_id,
        )
    )
    watch = tuple(
        i.component_id for i in sorted(exposed, key=lambda i: -tier_weight(graph, i.component_id))
    )
    steps: list[RolloutStep] = []

    def add(phase: str, action: str, components: tuple[str, ...] = ()) -> None:
        steps.append(RolloutStep(len(steps) + 1, phase, action, components))

    if is_incompatible(analysis):
        contracts = ", ".join(sorted(analysis.first_hop_contracts))
        add(
            "Expand",
            f"Deploy {root} serving both the old and the new {contracts} contract.",
            (analysis.root,),
        )
        for imp in direct:
            downstream = _downstream(analysis, imp.component_id)
            tail = f"; then check {', '.join(downstream)}" if downstream else ""
            add(
                "Migrate",
                f"Move {_label(graph, imp.component_id)} to the new contract "
                f"({graph.components[imp.component_id].criticality}){tail}.",
                (imp.component_id, *downstream),
            )
        add(
            "Contract",
            f"Remove the old contract from {root} once every consumer above runs the new version.",
            (analysis.root,),
        )
    else:
        hard = tuple(i.component_id for i in direct if i.risk is Risk.HIGH)
        if hard:
            add(
                "Prepare",
                "Confirm these direct consumers degrade gracefully without "
                f"{root} (timeout and fallback in place): {', '.join(hard)}.",
                hard,
            )
        add(
            "Notify",
            "Agree a maintenance window with the owning teams listed under Owners.",
            watch,
        )
        add(
            "Execute",
            f"Take {root} out of service in the window. Watch the exposed components, "
            "most critical first.",
            watch,
        )
        add("Restore", f"Bring {root} back and confirm every watched component recovers.", watch)
    return steps


# --- owners -----------------------------------------------------------------------------


@dataclass(frozen=True)
class OwnerExposure:
    team: str
    components: tuple[str, ...]
    worst_risk: Risk
    owns_tier0: bool


def owners(
    graph: DependencyGraph, analysis: ChangeAnalysis, config: RuleConfig | None = None
) -> list[OwnerExposure]:
    config = config or analysis.config
    teams: dict[str, list[Impact]] = {}
    for imp in analysis.impacts:
        if imp.hops:
            teams.setdefault(graph.components[imp.component_id].owner or "Unowned", []).append(imp)
    out = [
        OwnerExposure(
            team,
            tuple(sorted(i.component_id for i in imps)),
            max((i.risk for i in imps), key=config.rank),
            any(graph.components[i.component_id].criticality == "Tier 0" for i in imps),
        )
        for team, imps in teams.items()
    ]
    out.sort(key=lambda o: (-config.rank(o.worst_risk), not o.owns_tier0, o.team))
    return out
