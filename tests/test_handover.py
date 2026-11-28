import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from precedent.api import app
from precedent.handover import UnknownPersonError, build_handover

NOW = datetime(2026, 11, 28)
client = TestClient(app)


def test_decisions_marked_in_force_or_superseded(real):
    _, corpus, ledger = real
    pack = build_handover(corpus, ledger, "U001", "Staff", NOW)
    by_id = {d.record_id: d.status for d in pack.decisions}
    assert by_id["D002"] == "superseded" and by_id["D003"] == "in force"


def test_knowledge_concentration(real):
    _, corpus, ledger = real
    pack = build_handover(corpus, ledger, "U001", "Staff", NOW)
    assert pack.sole_decision_owner_of == ["P001", "P006", "P011", "P016"]


def test_restricted_work_is_invisible_to_staff_without_a_trace(real):
    _, corpus, ledger = real
    staff = build_handover(corpus, ledger, "U005", "Staff", NOW)
    manager = build_handover(corpus, ledger, "U005", "Manager", NOW)
    restricted = {"P005", "P010", "P015", "P020"}
    assert len(manager.decisions) == 8 and manager.sole_decision_owner_of == sorted(restricted)
    assert staff.decisions == [] and staff.sole_decision_owner_of == []
    every_item = (
        staff.decisions
        + staff.open_tasks
        + staff.questions
        + staff.unapproved_ideas
        + staff.outdated_repeats
        + staff.meetings_chaired
    )
    assert not {i.project_id for i in every_item} & restricted


def test_external_reader_gets_an_empty_pack(real):
    _, corpus, ledger = real
    pack = build_handover(corpus, ledger, "U001", "External", NOW)
    assert pack.attention_count == 0 and pack.decisions == [] and pack.questions == []


def test_ideas_exclude_values_that_were_ever_approved(real):
    _, corpus, ledger = real
    pack = build_handover(corpus, ledger, "U001", "Staff", NOW)
    ideas = {i.summary.split(" (")[0] for i in pack.unapproved_ideas if i.project_id == "P001"}
    assert "Friday 18:00" not in ideas  # approved as v1, later superseded
    assert "Friday 20:00" in ideas


def test_questions_point_to_their_answers(real):
    _, corpus, ledger = real
    pack = build_handover(corpus, ledger, "U016", "Staff", NOW)
    q = next(q for q in pack.questions if q.record_id == "M025")
    assert q.status == "answered by D003: Tuesday 10:00"


def test_open_tasks_listed(real):
    _, corpus, ledger = real
    pack = build_handover(corpus, ledger, "U016", "Staff", NOW)
    assert [t.record_id for t in pack.open_tasks] == ["T006", "T028"]


def test_time_bounds_the_pack(real):
    _, corpus, ledger = real
    early = build_handover(corpus, ledger, "U001", "Staff", datetime(2026, 8, 6))
    assert [d.record_id for d in early.decisions] == ["D002"]
    assert early.decisions[0].status == "in force"


def test_unknown_person(real):
    _, corpus, ledger = real
    with pytest.raises(UnknownPersonError):
        build_handover(corpus, ledger, "U999", "Staff", NOW)


def test_api_endpoints():
    people = client.get("/api/v1/people", params={"role": "Staff"}).json()
    assert len(people) == 30
    body = client.get("/api/v1/people/U005/handover", params={"role": "Staff"}).json()
    assert body["decisions"] == [] and "24-hour" not in json.dumps(body)
    body = client.get("/api/v1/people/U005/handover", params={"role": "Manager"}).json()
    assert len(body["decisions"]) == 8
    assert client.get("/api/v1/people/U999/handover", params={"role": "Staff"}).status_code == 404
