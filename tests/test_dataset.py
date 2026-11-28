from pathlib import Path

import openpyxl
import pytest

from aftershock.data import DatasetError, load_dataset


def test_participant_dataset_row_counts():
    ds = load_dataset()
    assert ds.summary() == {
        "components": 60,
        "dependencies": 107,
        "telemetry": 600,
        "changes": 36,
        "rules": 6,
    }


def test_dependency_vocabularies_are_closed():
    ds = load_dataset()
    assert {d["strength"] for d in ds.dependencies} <= {"Hard", "Soft", "Unknown"}
    assert {d["evidence"] for d in ds.dependencies} <= {"Confirmed", "Observed", "Inferred"}
    assert {d["contract_type"] for d in ds.dependencies} <= {"API", "Data", "Event", "Auth"}


def test_missing_file_raises(tmp_path: Path):
    with pytest.raises(DatasetError, match="not found"):
        load_dataset(tmp_path / "nope.xlsx")


def test_dangling_reference_raises(tmp_path: Path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    sheets = {
        "Components": [
            ("component_id", "name", "domain", "type", "criticality", "version", "owner"),
            ("S001", "a", "d", "API", "Tier 0", "v1", "Team A"),
        ],
        "Dependencies": [
            ("edge_id", "consumer_id", "provider_id", "contract_type", "strength", "evidence"),
            ("L001", "S001", "S999", "API", "Hard", "Confirmed"),
        ],
        "Telemetry": [
            (
                "observation_id",
                "timestamp",
                "consumer_id",
                "provider_id",
                "calls",
                "status",
                "latency_ms",
            )
        ],
        "Changes": [("change_id", "component_id", "change_type", "description", "urgency")],
        "Rules": [("rule", "description")],
    }
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(row)
    path = tmp_path / "bad.xlsx"
    wb.save(path)
    with pytest.raises(DatasetError, match="unknown component 'S999'"):
        load_dataset(path)
