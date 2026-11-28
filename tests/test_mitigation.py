import pytest

from aftershock.data import load_dataset
from aftershock.engine import analyze
from aftershock.graph import DependencyGraph
from aftershock.mitigation import exposure, mitigations, owners, rollout_plan
from aftershock.model import Risk
from tests.test_engine import graph


def named(*edges):
    """Like tests.test_engine.graph, but with criticality and owners set."""
    g = graph(*edges)
    meta = {
        "ROOT": ("Tier 1", "Team R"),
        "A": ("Tier 2", "Team A"),
        "B": ("Tier 0", "Team B"),
        "C": ("Tier 2", "Team A"),
    }
    comps = [
        {
            "component_id": cid,
            "criticality": meta.get(cid, ("Tier 2", "Team X"))[0],
            "owner": meta.get(cid, ("Tier 2", "Team X"))[1],
        }
        for cid in g.components
    ]
    recs = [
        {
            "edge_id": e.edge_id,
            "provider_id": e.provider,
            "consumer_id": e.consumer,
            "contract_type": e.contract_type,
            "strength": e.strength,
            "evidence": e.evidence,
        }
        for e in g.edges.values()
    ]
    return DependencyGraph.from_records(comps, recs)


CHAIN = (
    ("L1", "ROOT", "A", "API", "Hard", "Confirmed"),
    ("L2", "A", "B", "API", "Hard", "Confirmed"),
    ("L3", "ROOT", "C", "API", "Soft", "Confirmed"),
)


def test_exposure_weights_risk_and_criticality():
    g = named(*CHAIN)
    # A: High x Tier2 (1.0) + B: High x Tier0 (3.0) + C: Degraded x Tier2 (0.5)
    assert exposure(g, analyze(g, "ROOT", "Unavailable")) == pytest.approx(4.5)


def test_choke_point_edge_ranks_first():
    g = named(*CHAIN)
    best = mitigations(g, "ROOT", "Unavailable")[0]
    # Removing L1 shields both A and B (4.0 of 4.5).
    assert (best.action, best.edge.edge_id) == ("decouple", "L1")
    assert best.reduction == pytest.approx(4.0)
    assert {c.component_id for c in best.changes} == {"A", "B"}
    assert all(c.after is None for c in best.changes)


def test_fallback_softens_instead_of_removing():
    g = named(*CHAIN)
    fallback = next(
        m
        for m in mitigations(g, "ROOT", "Unavailable", limit=None)
        if m.action == "add_fallback" and m.edge.edge_id == "L1"
    )
    assert {(c.component_id, c.after) for c in fallback.changes} == {
        ("A", Risk.DEGRADED),
        ("B", Risk.DEGRADED),
    }


def test_incompatible_change_offers_keep_old_contract_on_first_hop():
    g = named(*CHAIN)
    actions = {(m.action, m.edge.edge_id) for m in mitigations(g, "ROOT", "API incompatible")}
    assert ("keep_old_contract", "L1") in actions
    assert ("decouple", "L1") not in actions


def test_no_mitigations_when_nothing_exposed():
    g = named(*CHAIN)
    assert mitigations(g, "ROOT", "Event incompatible") == []


def test_incompatible_rollout_is_expand_migrate_contract_least_critical_first():
    g = named(
        ("L1", "ROOT", "B", "API", "Hard", "Confirmed"),  # Tier 0
        ("L2", "ROOT", "A", "API", "Hard", "Confirmed"),  # Tier 2
    )
    steps = rollout_plan(g, analyze(g, "ROOT", "API incompatible"))
    assert [s.phase for s in steps] == ["Expand", "Migrate", "Migrate", "Contract"]
    assert steps[1].components[0] == "A"  # Tier 2 canary before Tier 0
    assert steps[2].components[0] == "B"


def test_unavailable_rollout_prepares_hard_direct_consumers():
    g = named(*CHAIN)
    steps = rollout_plan(g, analyze(g, "ROOT", "Unavailable"))
    assert [s.phase for s in steps] == ["Prepare", "Notify", "Execute", "Restore"]
    assert steps[0].components == ("A",)


def test_rollout_when_nothing_exposed():
    g = named(*CHAIN)
    steps = rollout_plan(g, analyze(g, "ROOT", "Event incompatible"))
    assert [s.phase for s in steps] == ["Ship"]


def test_owners_grouped_and_ranked_by_worst_risk():
    g = named(*CHAIN)
    result = owners(g, analyze(g, "ROOT", "Unavailable"))
    assert [(o.team, o.components, o.worst_risk) for o in result] == [
        ("Team B", ("B",), Risk.HIGH),
        ("Team A", ("A", "C"), Risk.HIGH),
    ]
    assert result[0].owns_tier0


def test_every_top_mitigation_on_practice_changes_is_verified_by_rerun():
    g = DependencyGraph.from_dataset(load_dataset())
    for ch in load_dataset().changes:
        for m in mitigations(g, ch["component_id"], ch["change_type"], limit=3):
            replacement = None
            if m.action == "add_fallback":
                import dataclasses

                replacement = dataclasses.replace(m.edge, strength="Soft")
            trial = analyze(
                g.with_edge(m.edge.edge_id, replacement), ch["component_id"], ch["change_type"]
            )
            assert exposure(g, trial) == pytest.approx(m.exposure_after)
            assert m.exposure_after < m.exposure_before
