"""Evidence profile, drift and catch-up: what the records say beyond the answer."""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from precedent.api import app
from precedent.cli import main
from precedent.insights import (
    ChangeKind,
    DriftKind,
    Standing,
    catch_up,
    drift,
    evidence_profile,
)
from precedent.ledger import Status
from tests.conftest import LIFECYCLE, T, doc, make

NOW = datetime(2026, 11, 28)
client = TestClient(app)


def standings(ledger, state) -> dict[str, str]:
    return {i.record_id: i.standing.value for i in evidence_profile(ledger, state).items}


# ---------------------------------------------------------------- evidence profile


def test_profile_ranks_every_value_statement_against_the_decision(real):
    _, _, ledger = real
    s = ledger.resolve("P001", NOW, "Staff")
    p = evidence_profile(ledger, s)
    assert (p.total, p.reliable) == (12, 2)
    assert p.counts == {
        "outdated": 5,
        "superseded": 1,
        "unapproved": 4,
        "in_force": 1,
        "agrees": 1,
    }
    by_id = standings(ledger, s)
    assert by_id["D003"] == "in_force" and by_id["N001"] == "agrees"
    assert by_id["D002"] == "superseded"
    assert by_id["M010"] == "outdated" and by_id["D004"] == "unapproved"
    assert [i.at for i in p.items] == sorted(i.at for i in p.items)


def test_profile_is_relative_to_the_moment_asked(real):
    """On 7 August, Friday 18:00 was in force: the same records rank differently."""
    _, _, ledger = real
    s = ledger.resolve("P001", datetime(2026, 8, 7), "Staff")
    by_id = standings(ledger, s)
    assert by_id["D002"] == "in_force"
    assert by_id["D001"] == "agrees" and by_id["D005"] == "agrees"
    assert by_id["M011"] == "unapproved"
    assert "D003" not in by_id  # not written yet
    assert "outdated" not in by_id.values()


def test_profile_before_any_approval_is_unresolved():
    _, ledger = make(*LIFECYCLE)
    s = ledger.resolve("P1", T(4, 12), "Staff")
    assert s.status is Status.NO_DECISION
    assert set(standings(ledger, s).values()) == {"unresolved"}
    assert drift(ledger, s) == []


def test_profile_marks_both_sides_of_a_conflict_disputed():
    _, ledger = make(
        doc("D1", 5, "Approved", "pilot size approved as 20 accounts for the initial pilot."),
        doc("D2", 7, "Approved", "pilot size approved as 30 accounts for the initial pilot."),
    )
    s = ledger.resolve("P1", T(8), "Staff")
    assert s.status is Status.CONFLICT
    assert standings(ledger, s) == {"D1": "disputed", "D2": "disputed"}
    assert drift(ledger, s) == []


@pytest.mark.parametrize("role", ["Staff", "External"])
def test_refused_projects_have_no_evidence_and_no_drift(real, role):
    _, _, ledger = real
    for pid in ("P005", "P010", "P015", "P020"):
        s = ledger.resolve(pid, NOW, role)
        assert s.status is Status.ACCESS_DENIED
        assert evidence_profile(ledger, s).items == [] and drift(ledger, s) == []


def test_manager_profile_of_a_restricted_project(real):
    _, _, ledger = real
    s = ledger.resolve("P005", NOW, "Manager")
    p = evidence_profile(ledger, s)
    assert p.reliable >= 2 and p.total > p.reliable


def test_unknown_project_has_no_evidence(real):
    _, _, ledger = real
    s = ledger.resolve("P999", NOW, "Manager")
    assert evidence_profile(ledger, s).items == []


# ---------------------------------------------------------------- drift


def test_drift_lists_who_kept_contradicting_the_decision_after_it_changed(real):
    _, _, ledger = real
    items = drift(ledger, ledger.resolve("P001", NOW, "Staff"))
    assert [d.record_id for d in items] == ["M010", "M019", "M018", "D004", "M002", "M003"]
    first = items[0]
    assert (first.author_name, first.value, first.kind) == (
        "Staff 09",
        "Friday 18:00",
        DriftKind.REPEATS_REPLACED,
    )
    assert first.hours_after == 3.0
    assert {d.kind for d in items if d.value == "Friday 20:00"} == {DriftKind.CONTRADICTS}
    assert all(d.at > d.since for d in items)


def test_records_before_the_change_are_not_drift(real):
    """M011 proposed Friday 20:00 before the revision: that is discussion, not drift."""
    _, _, ledger = real
    ids = {d.record_id for d in drift(ledger, ledger.resolve("P001", NOW, "Staff"))}
    assert "M011" not in ids and "D005" not in ids and "D001" not in ids


def test_no_drift_right_after_a_decision(real):
    _, _, ledger = real
    assert drift(ledger, ledger.resolve("P001", datetime(2026, 8, 8, 10), "Staff")) == []


# ---------------------------------------------------------------- catch-up


def test_catch_up_reports_the_change_and_its_reason(real):
    _, _, ledger = real
    cu = catch_up(ledger, "Staff", datetime(2026, 8, 7), datetime(2026, 8, 12))
    assert cu.not_visible == 4
    atlas = next(c for c in cu.changes if c.after.project_id == "P001")
    assert atlas.kind is ChangeKind.CHANGED
    assert (atlas.before.current.value, atlas.after.current.value) == (
        "Friday 18:00",
        "Tuesday 10:00",
    )
    assert [s.record_id for s in atlas.steps] == ["D003"]
    assert atlas.after.rationale == "customer acceptance criteria changed"
    assert {d.author_name for d in atlas.drift} >= {"Staff 09", "Staff 13", "Staff 18"}
    assert atlas.new_questions and all(q.startswith("M") for q in atlas.new_questions)


def test_catch_up_is_ordered_and_new_decisions_are_marked(real):
    _, _, ledger = real
    cu = catch_up(ledger, "Staff", datetime(2026, 8, 7), datetime(2026, 8, 12))
    times = [c.at for c in cu.changes if c.at]
    assert times == sorted(times)
    beacon = next(c for c in cu.changes if c.after.project_id == "P002")
    assert beacon.kind is ChangeKind.DECIDED and beacon.before.current is None


def test_catch_up_over_an_empty_window_changes_nothing(real):
    _, _, ledger = real
    moment = datetime(2026, 9, 30)
    cu = catch_up(ledger, "Staff", moment, moment)
    assert cu.changes == [] and len(cu.unchanged) == 16


def test_catch_up_never_describes_projects_the_role_cannot_open(real):
    _, _, ledger = real
    staff = catch_up(ledger, "Staff", datetime(2026, 8, 1), NOW)
    assert {c.after.project_id for c in staff.changes} & {"P005", "P010", "P015", "P020"} == set()
    external = catch_up(ledger, "External", datetime(2026, 8, 1), NOW)
    assert (external.changes, external.unchanged, external.not_visible) == ([], [], 20)


def test_catch_up_rejects_a_reversed_window(real):
    _, _, ledger = real
    with pytest.raises(ValueError):
        catch_up(ledger, "Staff", NOW, datetime(2026, 8, 1))


def test_conflict_in_window_is_reported():
    _, ledger = make(
        doc("D1", 5, "Approved", "pilot size approved as 20 accounts for the initial pilot."),
        doc("D2", 7, "Approved", "pilot size approved as 30 accounts for the initial pilot."),
    )
    cu = catch_up(ledger, "Staff", T(6), T(8))
    assert [c.kind for c in cu.changes] == [ChangeKind.CONFLICT]


# ---------------------------------------------------------------- surfaces


def test_state_endpoint_carries_evidence_and_drift():
    body = client.get(
        "/api/v1/projects/P001/state", params={"role": "Staff", "as_of": "2026-11-28T00:00"}
    ).json()
    assert body["evidence"]["total"] == 12 and body["evidence"]["reliable"] == 2
    assert body["drift"][0]["author_name"] == "Staff 09"
    assert body["drift"][0]["kind"] == "repeats_replaced"


def test_ask_response_carries_evidence():
    body = client.post(
        "/api/v1/ask", json={"question": "release window for Atlas checkout", "role": "Staff"}
    ).json()
    assert body["state"]["evidence"]["reliable"] == 2 and len(body["state"]["drift"]) == 6


def test_changes_endpoint():
    r = client.get(
        "/api/v1/changes",
        params={"role": "Staff", "since": "2026-08-07T00:00", "until": "2026-08-12T00:00"},
    )
    assert r.status_code == 200
    body = r.json()
    atlas = next(c for c in body["changes"] if c["project_id"] == "P001")
    assert atlas["before"]["value"] == "Friday 18:00" and atlas["after"]["value"] == "Tuesday 10:00"
    assert atlas["steps"][0]["record_id"] == "D003" and body["not_visible"] == 4


def test_changes_endpoint_validates_input():
    bad = client.get(
        "/api/v1/changes",
        params={"role": "Staff", "since": "2026-08-12T00:00", "until": "2026-08-01T00:00"},
    )
    assert bad.status_code == 422
    assert client.get("/api/v1/changes", params={"role": "Staff"}).status_code == 422
    assert (
        client.get("/api/v1/changes", params={"role": "Intern", "since": "2026-08-01"}).status_code
        == 422
    )


def test_cli_catchup(capsys):
    code = main(["catchup", "--since", "2026-08-07", "--until", "2026-08-12", "--role", "Staff"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Atlas checkout, release window: Friday 18:00 -> Tuesday 10:00 (changed)" in out
    assert "4 projects not visible to Staff" in out


def test_standing_values_are_stable():
    """The UI and MCP clients key on these strings."""
    assert [s.value for s in Standing] == [
        "in_force",
        "agrees",
        "superseded",
        "outdated",
        "unapproved",
        "disputed",
        "unresolved",
    ]
