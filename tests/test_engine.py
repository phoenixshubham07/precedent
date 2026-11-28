"""Rule engine tests.

Two kinds:
1. Hand-built graphs, one per rule, each small enough to check by eye.
2. An independent oracle: brute-force enumeration of every simple path on the real
   dataset, compared with the engine for all 36 practice changes under every rule
   interpretation.
"""

from __future__ import annotations

import itertools

import pytest

from aftershock.data import load_dataset
from aftershock.engine import analyze
from aftershock.graph import DependencyGraph
from aftershock.model import ChangeTypeError, Risk, RuleConfig, UnknownComponentError


def graph(*edges: tuple[str, str, str, str, str, str]) -> DependencyGraph:
    """edges: (edge_id, provider, consumer, contract, strength, evidence)"""
    ids = sorted({e[1] for e in edges} | {e[2] for e in edges} | {"ROOT"})
    return DependencyGraph.from_records(
        [{"component_id": i} for i in ids],
        [
            {
                "edge_id": e,
                "provider_id": p,
                "consumer_id": c,
                "contract_type": ct,
                "strength": s,
                "evidence": ev,
            }
            for e, p, c, ct, s, ev in edges
        ],
    )


def risks(analysis) -> dict[str, str]:
    return {i.component_id: i.risk.value for i in analysis.impacts}


# --- R4: edge risk ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("strength", "evidence", "expected"),
    [
        ("Hard", "Confirmed", "High"),
        ("Hard", "Observed", "High"),
        ("Hard", "Inferred", "Uncertain"),
        ("Soft", "Confirmed", "Degraded"),
        ("Soft", "Observed", "Degraded"),
        ("Soft", "Inferred", "Uncertain"),
        ("Unknown", "Confirmed", "Uncertain"),
        ("Unknown", "Observed", "Uncertain"),
        ("Unknown", "Inferred", "Uncertain"),
    ],
)
def test_edge_risk(strength, evidence, expected):
    g = graph(("L1", "ROOT", "A", "API", strength, evidence))
    assert risks(analyze(g, "ROOT", "Unavailable")) == {"A": expected}


# --- R1: direction ------------------------------------------------------------------


def test_impact_flows_provider_to_consumer_only():
    # A consumes ROOT; ROOT consumes B. Changing ROOT exposes A, not B.
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "B", "ROOT", "API", "Hard", "Confirmed"),
    )
    assert risks(analyze(g, "ROOT", "Unavailable")) == {"A": "High"}


# --- R2 / R3: contract filtering ------------------------------------------------------


def test_incompatible_filters_first_hop_by_contract():
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "ROOT", "B", "Event", "Hard", "Confirmed"),
    )
    assert risks(analyze(g, "ROOT", "API incompatible")) == {"A": "High"}
    assert risks(analyze(g, "ROOT", "Event incompatible")) == {"B": "High"}
    assert risks(analyze(g, "ROOT", "Auth incompatible")) == {}


def test_unavailable_uses_every_first_hop_contract():
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "ROOT", "B", "Event", "Hard", "Confirmed"),
        ("L3", "ROOT", "C", "Auth", "Hard", "Confirmed"),
        ("L4", "ROOT", "D", "Data", "Hard", "Confirmed"),
    )
    assert set(risks(analyze(g, "ROOT", "Unavailable"))) == {"A", "B", "C", "D"}


def test_after_first_hop_any_contract_propagates():
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "A", "B", "Event", "Hard", "Confirmed"),
    )
    assert risks(analyze(g, "ROOT", "API incompatible")) == {"A": "High", "B": "High"}


def test_schema_mapping_is_configurable():
    g = graph(("L1", "ROOT", "A", "Data", "Hard", "Confirmed"))
    assert risks(analyze(g, "ROOT", "Schema incompatible")) == {"A": "High"}
    literal = RuleConfig(schema_contract=None)
    assert risks(analyze(g, "ROOT", "Schema incompatible", literal)) == {}


# --- R5: weakest link, strongest path, cycles ------------------------------------------


def test_path_risk_is_weakest_link():
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "A", "B", "API", "Soft", "Confirmed"),
        ("L3", "B", "C", "API", "Hard", "Confirmed"),
    )
    assert risks(analyze(g, "ROOT", "Unavailable")) == {
        "A": "High",
        "B": "Degraded",
        "C": "Degraded",
    }


def test_strongest_path_wins_even_if_longer():
    g = graph(
        ("L1", "ROOT", "T", "API", "Soft", "Confirmed"),  # short, Degraded
        ("L2", "ROOT", "A", "API", "Hard", "Confirmed"),  # long, High
        ("L3", "A", "B", "API", "Hard", "Confirmed"),
        ("L4", "B", "T", "API", "Hard", "Confirmed"),
    )
    impact = analyze(g, "ROOT", "Unavailable").by_component()["T"]
    assert impact.risk is Risk.HIGH
    assert [e.edge_id for e in impact.path] == ["L2", "L3", "L4"]


def test_reported_path_is_shortest_among_strongest():
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "A", "B", "API", "Hard", "Confirmed"),
        ("L3", "B", "T", "API", "Hard", "Confirmed"),
        ("L4", "A", "T", "API", "Hard", "Confirmed"),
    )
    impact = analyze(g, "ROOT", "Unavailable").by_component()["T"]
    assert [e.edge_id for e in impact.path] == ["L1", "L4"]
    assert not impact.direct


def test_cycles_terminate():
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "A", "B", "API", "Hard", "Confirmed"),
        ("L3", "B", "A", "API", "Hard", "Confirmed"),
        ("L4", "B", "ROOT", "API", "Hard", "Confirmed"),
    )
    assert risks(analyze(g, "ROOT", "Unavailable")) == {"A": "High", "B": "High"}


def test_loop_back_through_root_does_not_bypass_contract_filter():
    # ROOT -API-> A -> ROOT -Event-> B: B must not be reached on an API change.
    g = graph(
        ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
        ("L2", "A", "ROOT", "API", "Hard", "Confirmed"),
        ("L3", "ROOT", "B", "Event", "Hard", "Confirmed"),
    )
    assert risks(analyze(g, "ROOT", "API incompatible")) == {"A": "High"}


def test_risk_order_is_configurable():
    g = graph(
        ("L1", "ROOT", "A", "API", "Soft", "Confirmed"),
        ("L2", "A", "B", "API", "Unknown", "Confirmed"),
    )
    default = analyze(g, "ROOT", "Unavailable")
    assert risks(default)["B"] == "Uncertain"
    flipped = RuleConfig(risk_order=(Risk.DEGRADED, Risk.UNCERTAIN, Risk.HIGH))
    assert risks(analyze(g, "ROOT", "Unavailable", flipped))["B"] == "Degraded"


def test_root_reported_only_when_configured():
    g = graph(("L1", "ROOT", "A", "API", "Hard", "Confirmed"))
    assert ("ROOT", "High") not in analyze(g, "ROOT", "Unavailable").pairs()
    with_root = analyze(g, "ROOT", "Unavailable", RuleConfig(include_root=True))
    assert ("ROOT", "High") in with_root.pairs()


# --- input errors ---------------------------------------------------------------------


def test_unknown_component_raises():
    g = graph(("L1", "ROOT", "A", "API", "Hard", "Confirmed"))
    with pytest.raises(UnknownComponentError, match="S999"):
        analyze(g, "S999", "Unavailable")


@pytest.mark.parametrize("bad", ["", "Broken", "Grpc incompatible", "API compatible"])
def test_unknown_change_type_raises(bad):
    g = graph(("L1", "ROOT", "A", "API", "Hard", "Confirmed"))
    with pytest.raises(ChangeTypeError):
        analyze(g, "ROOT", bad)


def test_change_type_parsing_is_forgiving_about_case_and_spaces():
    g = graph(("L1", "ROOT", "A", "API", "Hard", "Confirmed"))
    assert risks(analyze(g, "ROOT", "  api   INCOMPATIBLE ")) == {"A": "High"}
    assert risks(analyze(g, "ROOT", "unavailable")) == {"A": "High"}


# --- independent oracle on the real dataset ---------------------------------------------


def oracle(g: DependencyGraph, root: str, change_type: str, config: RuleConfig):
    """Enumerate every simple path from the root; best level and shortest hop count."""
    from aftershock.model import first_hop_contracts

    allowed = first_hop_contracts(change_type, config)
    best: dict[str, tuple[int, int]] = {}  # node -> (rank, hops)

    def walk(node: str, rank: int, hops: int, on_path: set[str]) -> None:
        for e in g.consumers_of(node):
            if e.consumer in on_path or (node == root and e.contract_type not in allowed):
                continue
            r = min(rank, config.rank(e.risk))
            cur = best.get(e.consumer)
            if cur is None or (r, -(hops + 1)) > (cur[0], -cur[1]):
                best[e.consumer] = (r, hops + 1)
            on_path.add(e.consumer)
            walk(e.consumer, r, hops + 1, on_path)
            on_path.remove(e.consumer)

    walk(root, config.rank(Risk.HIGH), 0, {root})
    return best


CONFIGS = [
    RuleConfig(schema_contract=s, risk_order=o)
    for s, o in itertools.product(
        ["Data", None],
        [
            (Risk.UNCERTAIN, Risk.DEGRADED, Risk.HIGH),
            (Risk.DEGRADED, Risk.UNCERTAIN, Risk.HIGH),
        ],
    )
]


@pytest.fixture(scope="module")
def real():
    ds = load_dataset()
    return DependencyGraph.from_dataset(ds), ds.changes


@pytest.mark.parametrize("config", CONFIGS, ids=lambda c: f"{c.schema_contract}-{c.risk_order[0]}")
def test_engine_matches_brute_force_oracle_on_all_practice_changes(real, config):
    g, changes = real
    for ch in changes:
        root, ctype = ch["component_id"], ch["change_type"]
        result = analyze(g, root, ctype, config).by_component()
        expected = oracle(g, root, ctype, config)
        assert set(result) == set(expected), ch["change_id"]
        for node, (rank, hops) in expected.items():
            impact = result[node]
            assert config.rank(impact.risk) == rank, (ch["change_id"], node)
            assert impact.hops == hops, (ch["change_id"], node)
            # The reported path is a real, valid path that earns the reported level.
            assert impact.path[0].provider == root
            assert impact.path[-1].consumer == node
            for a, b in itertools.pairwise(impact.path):
                assert a.consumer == b.provider
            assert min(config.rank(e.risk) for e in impact.path) == rank


def test_known_practice_results(real):
    g, _ = real
    assert analyze(g, "S002", "Event incompatible").pairs() == {("S003", "High")}
    big = analyze(g, "S006", "Unavailable")
    assert len(big.impacts) == 22
    assert big.by_component()["S009"].risk is Risk.HIGH
