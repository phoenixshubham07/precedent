"""Domain model: components, typed edges, risk levels and rule configuration.

Rule references (R1-R5) point to the Rules sheet; see docs/rules.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

CONTRACT_TYPES: frozenset[str] = frozenset({"API", "Data", "Event", "Auth"})
STRENGTHS: frozenset[str] = frozenset({"Hard", "Soft", "Unknown"})
EVIDENCE: frozenset[str] = frozenset({"Confirmed", "Observed", "Inferred"})


class Risk(StrEnum):
    HIGH = "High"
    DEGRADED = "Degraded"
    UNCERTAIN = "Uncertain"


class ChangeTypeError(ValueError):
    """The change type is not one the rules define."""


class UnknownComponentError(KeyError):
    """The component ID does not exist in the dependency graph."""

    def __str__(self) -> str:
        return f"unknown component: {self.args[0]}"


@dataclass(frozen=True)
class RuleConfig:
    """Interpretations of the ambiguous rules. Each field answers one open question in
    docs/rules.md, so a ruling from the organizers is a one-line change."""

    # Q1: which contract type a "Schema incompatible" change hits on the first hop.
    # None means it matches no contract type, so it affects nothing.
    schema_contract: str | None = "Data"
    # Q2: total order of risk levels, weakest first. R5's "weakest link" needs one.
    risk_order: tuple[Risk, Risk, Risk] = (Risk.UNCERTAIN, Risk.DEGRADED, Risk.HIGH)
    # Q3: whether the changed component itself is reported, as High (R5 "root High").
    include_root: bool = False

    def __post_init__(self) -> None:
        if set(self.risk_order) != set(Risk) or len(self.risk_order) != len(Risk):
            raise ValueError("risk_order must list each risk level exactly once")
        if self.schema_contract is not None and self.schema_contract not in CONTRACT_TYPES:
            raise ValueError(f"schema_contract must be one of {sorted(CONTRACT_TYPES)} or None")

    def rank(self, risk: Risk) -> int:
        return self.risk_order.index(risk)


@dataclass(frozen=True)
class Component:
    component_id: str
    name: str
    domain: str
    type: str
    criticality: str
    version: str
    owner: str


@dataclass(frozen=True)
class Edge:
    """`consumer` relies on `provider`; impact travels provider -> consumer (R1)."""

    edge_id: str
    consumer: str
    provider: str
    contract_type: str
    strength: str
    evidence: str

    def __post_init__(self) -> None:
        if self.contract_type not in CONTRACT_TYPES:
            raise ValueError(f"{self.edge_id}: unknown contract_type {self.contract_type!r}")
        if self.strength not in STRENGTHS:
            raise ValueError(f"{self.edge_id}: unknown strength {self.strength!r}")
        if self.evidence not in EVIDENCE:
            raise ValueError(f"{self.edge_id}: unknown evidence {self.evidence!r}")

    @property
    def risk(self) -> Risk:
        """R4: Unknown or Inferred -> Uncertain; Hard -> High; Soft -> Degraded."""
        if self.strength == "Unknown" or self.evidence == "Inferred":
            return Risk.UNCERTAIN
        return Risk.HIGH if self.strength == "Hard" else Risk.DEGRADED


def first_hop_contracts(change_type: str, config: RuleConfig) -> frozenset[str]:
    """R2: contract types a change can travel along on the first hop out of the root."""
    text = " ".join(change_type.split())
    if text.casefold() == "unavailable":
        return CONTRACT_TYPES
    parts = text.split(" ")
    if len(parts) == 2 and parts[1].casefold() == "incompatible":
        contract = next((c for c in CONTRACT_TYPES if c.casefold() == parts[0].casefold()), None)
        if contract is not None:
            return frozenset({contract})
        if parts[0].casefold() == "schema":
            if config.schema_contract is None:
                return frozenset()
            return frozenset({config.schema_contract})
    raise ChangeTypeError(
        f"unknown change type {change_type!r}; expected 'Unavailable' or "
        "'<API|Data|Event|Auth|Schema> incompatible'"
    )
