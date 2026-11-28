"""Typed report models shared by every surface (API, CLI, MCP).

`build_report` is the one place an analysis is assembled, so all surfaces return the
same answer for the same input.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from aftershock import __version__
from aftershock.engine import analyze
from aftershock.graph import DependencyGraph
from aftershock.mitigation import exposure, mitigations, owners, rollout_plan
from aftershock.model import Edge, Risk, RuleConfig


class RuleOptions(BaseModel):
    """Interpretation of the ambiguous rules (docs/rules.md)."""

    schema_contract: Literal["API", "Data", "Event", "Auth"] | None = Field(
        "Data", description="Contract hit by 'Schema incompatible'; null = none (Q1)"
    )
    risk_order: Literal["degraded_above_uncertain", "uncertain_above_degraded"] = Field(
        "degraded_above_uncertain", description="Total order used for weakest link (Q2)"
    )
    include_root: bool = Field(False, description="List the changed component as High (Q3)")

    def to_config(self) -> RuleConfig:
        order = (
            (Risk.UNCERTAIN, Risk.DEGRADED, Risk.HIGH)
            if self.risk_order == "degraded_above_uncertain"
            else (Risk.DEGRADED, Risk.UNCERTAIN, Risk.HIGH)
        )
        return RuleConfig(self.schema_contract, order, self.include_root)


class AnalyzeRequest(BaseModel):
    component_id: str = Field(..., examples=["S006"])
    change_type: str = Field(..., examples=["Unavailable", "API incompatible"])
    rules: RuleOptions = Field(default_factory=RuleOptions)
    mitigation_limit: int = Field(5, ge=0, le=50)


class EdgeOut(BaseModel):
    edge_id: str
    provider_id: str
    consumer_id: str
    contract_type: str
    strength: str
    evidence: str
    risk: Risk

    @classmethod
    def of(cls, e: Edge) -> EdgeOut:
        return cls(
            edge_id=e.edge_id,
            provider_id=e.provider,
            consumer_id=e.consumer,
            contract_type=e.contract_type,
            strength=e.strength,
            evidence=e.evidence,
            risk=e.risk,
        )


class ComponentOut(BaseModel):
    component_id: str
    name: str
    domain: str
    type: str
    criticality: str
    version: str
    owner: str


class ImpactOut(BaseModel):
    component: ComponentOut
    risk: Risk
    hops: int
    dependency: Literal["root", "direct", "indirect"]
    path: list[EdgeOut]


class RiskChangeOut(BaseModel):
    component_id: str
    before: Risk
    after: Risk | None


class MitigationOut(BaseModel):
    action: Literal["add_fallback", "keep_old_contract", "decouple"]
    edge: EdgeOut
    title: str
    rationale: str
    exposure_before: float
    exposure_after: float
    reduction_pct: float
    risk_changes: list[RiskChangeOut]


class RolloutStepOut(BaseModel):
    order: int
    phase: str
    action: str
    components: list[str]


class OwnerOut(BaseModel):
    team: str
    components: list[str]
    worst_risk: Risk
    owns_tier0: bool


class Summary(BaseModel):
    exposed: int
    by_risk: dict[str, int]
    direct: int
    indirect: int
    exposure: float = Field(description="Sum of risk weight x criticality weight")


class AnalysisReport(BaseModel):
    engine_version: str
    root: ComponentOut
    change_type: str
    first_hop_contracts: list[str]
    rules: RuleOptions
    summary: Summary
    impacts: list[ImpactOut]
    mitigations: list[MitigationOut]
    rollout: list[RolloutStepOut]
    owners: list[OwnerOut]


def component_out(graph: DependencyGraph, component_id: str) -> ComponentOut:
    c = graph.components[component_id]
    return ComponentOut(**c.__dict__)


def build_report(
    graph: DependencyGraph,
    component_id: str,
    change_type: str,
    rules: RuleOptions | None = None,
    mitigation_limit: int = 5,
) -> AnalysisReport:
    rules = rules or RuleOptions()
    config = rules.to_config()
    result = analyze(graph, component_id, change_type, config)
    exposed = [i for i in result.impacts if i.hops]
    by_risk = {r.value: sum(1 for i in exposed if i.risk is r) for r in Risk}

    return AnalysisReport(
        engine_version=__version__,
        root=component_out(graph, component_id),
        change_type=" ".join(change_type.split()),
        first_hop_contracts=sorted(result.first_hop_contracts),
        rules=rules,
        summary=Summary(
            exposed=len(exposed),
            by_risk=by_risk,
            direct=sum(1 for i in exposed if i.direct),
            indirect=sum(1 for i in exposed if i.hops > 1),
            exposure=round(exposure(graph, result), 3),
        ),
        impacts=[
            ImpactOut(
                component=component_out(graph, i.component_id),
                risk=i.risk,
                hops=i.hops,
                dependency="root" if not i.hops else ("direct" if i.direct else "indirect"),
                path=[EdgeOut.of(e) for e in i.path],
            )
            for i in result.impacts
        ],
        mitigations=[
            MitigationOut(
                action=m.action,
                edge=EdgeOut.of(m.edge),
                title=m.title,
                rationale=m.rationale,
                exposure_before=round(m.exposure_before, 3),
                exposure_after=round(m.exposure_after, 3),
                reduction_pct=round(m.reduction_pct, 1),
                risk_changes=[
                    RiskChangeOut(component_id=c.component_id, before=c.before, after=c.after)
                    for c in m.changes
                ],
            )
            for m in mitigations(graph, component_id, change_type, config, mitigation_limit)
        ],
        rollout=[
            RolloutStepOut(
                order=s.order, phase=s.phase, action=s.action, components=list(s.components)
            )
            for s in rollout_plan(graph, result)
        ],
        owners=[
            OwnerOut(
                team=o.team,
                components=list(o.components),
                worst_risk=o.worst_risk,
                owns_tier0=o.owns_tier0,
            )
            for o in owners(graph, result, config)
        ],
    )
