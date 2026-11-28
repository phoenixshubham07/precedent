from datetime import timedelta

import pytest

from precedent.corpus import UnknownRoleError
from precedent.ledger import Status
from tests.conftest import LIFECYCLE, T, doc, make, msg


@pytest.fixture
def lifecycle():
    return make(*LIFECYCLE)


# --- time ----------------------------------------------------------------------------------


def test_before_any_record(lifecycle):
    _, ledger = lifecycle
    assert ledger.resolve("P1", T(1), "Staff").status is Status.NO_RECORDS


def test_draft_only_is_not_a_decision(lifecycle):
    _, ledger = lifecycle
    s = ledger.resolve("P1", T(4, 12), "Staff")
    assert s.status is Status.NO_DECISION
    assert [p.value for p in s.proposals] == ["Friday 18:00"]
    assert s.confidence == 0.0


def test_first_approval(lifecycle):
    _, ledger = lifecycle
    s = ledger.resolve("P1", T(6), "Staff")
    assert (s.status, s.current.value, s.current.record_id) == (
        Status.ANSWERED,
        "Friday 18:00",
        "D2",
    )
    assert s.rationale == "initial approval; no change has been recorded"


def test_revision_supersedes_and_carries_reason(lifecycle):
    _, ledger = lifecycle
    s = ledger.resolve("P1", T(12), "Staff")
    assert s.current.value == "Tuesday 10:00"
    assert s.rationale == "customer acceptance criteria changed"
    assert s.primary_sources == ["D3", "N1"]
    assert s.supporting_sources == ["D2"]
    assert s.confidence == 1.0


def test_as_of_is_inclusive(lifecycle):
    _, ledger = lifecycle
    assert ledger.resolve("P1", T(8, 9), "Staff").current.record_id == "D3"
    assert ledger.resolve("P1", T(8, 9) - timedelta(minutes=1), "Staff").current.record_id == "D2"


def test_meeting_after_decision_is_seen_only_after_it_happens(lifecycle):
    _, ledger = lifecycle
    assert ledger.resolve("P1", T(8, 10), "Staff").confirmations == []
    assert ledger.resolve("P1", T(8, 11), "Staff").confirmations == ["N1"]


# --- authority -----------------------------------------------------------------------------


def test_newest_unapproved_note_does_not_win(lifecycle):
    _, ledger = lifecycle
    s = ledger.resolve("P1", T(12), "Staff")
    assert s.current.value == "Tuesday 10:00"
    alt = {a.value: a.record_ids for a in s.alternatives}
    assert set(alt["Friday 20:00"]) == {"M1", "D4"}


def test_stale_echoes_are_flagged_not_believed(lifecycle):
    _, ledger = lifecycle
    s = ledger.resolve("P1", T(12), "Staff")
    assert {m.value: set(m.record_ids) for m in s.stale} == {"Friday 18:00": {"D5", "M2"}}


def test_a_chat_message_claiming_approval_is_hearsay():
    _, ledger = make(
        doc("D1", 5, "Approved", "release window approved as Friday 18:00 for the initial pilot."),
        msg("M1", 6, "release window approved as Sunday 09:00 for the initial pilot."),
    )
    assert ledger.resolve("P1", T(7), "Staff").current.value == "Friday 18:00"


def test_implicit_supersession_by_later_revision_without_link():
    _, ledger = make(
        doc("D1", 5, "Approved", "pilot size approved as 20 accounts for the initial pilot."),
        doc(
            "D2",
            7,
            "Approved",
            "Final revision: pilot size is 50 accounts, replacing 20 accounts; reason: demand grew.",
        ),
    )
    s = ledger.resolve("P1", T(8), "Staff")
    assert (s.status, s.current.record_id) == (Status.ANSWERED, "D2")
    assert s.history[0].superseded_by == "D2"


def test_two_unlinked_approvals_that_disagree_are_a_conflict():
    _, ledger = make(
        doc("D1", 5, "Approved", "pilot size approved as 20 accounts for the initial pilot."),
        doc("D2", 7, "Approved", "pilot size approved as 30 accounts for the initial pilot."),
    )
    s = ledger.resolve("P1", T(8), "Staff")
    assert s.status is Status.CONFLICT
    assert {c.record_id for c in s.conflicts} == {"D1", "D2"}
    assert s.confidence < 0.5


def test_later_meeting_contradicting_decision_lowers_confidence():
    from tests.conftest import meeting

    _, ledger = make(
        doc("D1", 5, "Approved", "pilot size approved as 20 accounts for the initial pilot."),
        meeting(
            "N1",
            6,
            "Review of Atlas checkout: budget cut. The manager confirmed 10 accounts for pilot size.",
        ),
    )
    s = ledger.resolve("P1", T(7), "Staff")
    assert s.current.value == "20 accounts"
    assert s.contradicting_confirmations == ["N1"]
    assert s.confidence < 0.6


# --- access --------------------------------------------------------------------------------


def test_external_sees_nothing(lifecycle):
    _, ledger = lifecycle
    s = ledger.resolve("P1", T(12), "External")
    assert s.status is Status.ACCESS_DENIED
    assert s.current is None and s.history == [] and s.alternatives == []


def test_restricted_project_hidden_from_staff_visible_to_manager():
    restricted = [
        doc(r.record_id, r.timestamp.day, r.status, r.text, r.supersedes, vis="Restricted")
        for r in LIFECYCLE
        if r.status
    ]
    _, ledger = make(*restricted)
    assert ledger.resolve("P1", T(12), "Staff").status is Status.ACCESS_DENIED
    assert ledger.resolve("P1", T(12), "Manager").current.value == "Tuesday 10:00"


def test_restricted_revision_is_invisible_to_staff_on_a_mixed_project():
    _, ledger = make(
        doc("D1", 5, "Approved", "pilot size approved as 20 accounts for the initial pilot."),
        doc(
            "D2",
            7,
            "Approved",
            "Final revision: pilot size is 50 accounts, replacing 20 accounts; reason: confidential.",
            supersedes="D1",
            vis="Restricted",
        ),
    )
    staff = ledger.resolve("P1", T(8), "Staff")
    assert staff.current.value == "20 accounts"
    assert "confidential" not in str(staff.__dict__)
    assert ledger.resolve("P1", T(8), "Manager").current.value == "50 accounts"


def test_roles_are_case_insensitive_and_unknown_roles_rejected(lifecycle):
    _, ledger = lifecycle
    assert ledger.resolve("P1", T(12), "staff").status is Status.ANSWERED
    with pytest.raises(UnknownRoleError):
        ledger.resolve("P1", T(12), "Intern")


def test_unknown_project(lifecycle):
    _, ledger = lifecycle
    assert ledger.resolve("P9", T(12), "Staff").status is Status.UNKNOWN_PROJECT


# --- real data -----------------------------------------------------------------------------


def test_metadata_suite_passes_completely(real):
    from precedent.benchmark import evaluate_suite, synthesize_suite

    _, corpus, ledger = real
    suite = synthesize_suite(corpus)
    assert len(suite) == 900
    report = evaluate_suite(corpus, ledger, suite)
    assert report.failures == []


def test_attribute_vocabulary_is_learned(real):
    _, corpus, ledger = real
    assert len(ledger.vocabulary) == 10
    assert all(len(ledger.attributes[p]) == 1 for p in corpus.projects)
