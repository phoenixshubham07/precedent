import csv
import json
from pathlib import Path

import pytest

from aftershock.benchmark import (
    ChangeRequest,
    load_changes,
    load_key,
    prf,
    run,
    score,
    write_outputs,
)
from aftershock.cli import main
from aftershock.data import DatasetError, load_dataset
from aftershock.graph import DependencyGraph


@pytest.fixture(scope="module")
def g():
    return DependencyGraph.from_dataset(load_dataset())


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return path


# --- metrics (competition protocol) -----------------------------------------------------


def test_both_empty_is_correct():
    assert prf(set(), set()).f1 == 1.0


def test_predicting_nothing_when_something_expected_scores_zero():
    assert prf(set(), {("S1", "High")}).f1 == 0.0


def test_partial_overlap():
    m = prf({("A", "High"), ("B", "High")}, {("A", "High"), ("C", "High")})
    assert (m.precision, m.recall) == (0.5, 0.5)
    assert m.f1 == pytest.approx(0.5)


def test_wrong_risk_label_is_a_miss_on_pairs():
    m = prf({("A", "Degraded")}, {("A", "High")})
    assert m.f1 == 0.0


# --- loading ---------------------------------------------------------------------------


def test_loads_practice_changes_from_workbook():
    reqs = load_changes("data/raw/PS04_Before_It_Breaks.xlsx")
    assert len(reqs) == 36
    assert reqs[0] == ChangeRequest("CH001", "S036", "Unavailable")


def test_loads_changes_from_csv(tmp_path):
    p = write_csv(
        tmp_path / "c.csv",
        ["change_id", "component_id", "change_type"],
        [["J1", "S006", "Unavailable"], ["", "", ""]],
    )
    assert load_changes(p) == [ChangeRequest("J1", "S006", "Unavailable")]


def test_missing_columns_rejected(tmp_path):
    p = write_csv(tmp_path / "c.csv", ["id", "component"], [["J1", "S006"]])
    with pytest.raises(DatasetError, match="missing columns"):
        load_changes(p)


def test_unsupported_file_type(tmp_path):
    p = tmp_path / "c.txt"
    p.write_text("x")
    with pytest.raises(DatasetError, match="unsupported"):
        load_changes(p)


# --- an unseen-input run, as on evaluation day -------------------------------------------


def test_unseen_run_scores_and_isolates_bad_rows(g, tmp_path):
    changes = write_csv(
        tmp_path / "jury_in.csv",
        ["change_id", "component_id", "change_type"],
        [
            ["J1", "S002", "Event incompatible"],
            ["J2", "S002", "Auth incompatible"],
            ["J3", "S999", "Unavailable"],  # unknown component
            ["J4", "S002", "Teleported"],  # unknown change type
        ],
    )
    key = write_csv(
        tmp_path / "key.csv",
        ["change_id", "component_id", "risk"],
        [["J1", "S003", "High"], ["J2", "", ""]],
    )
    results = run(g, load_changes(changes))
    assert [r.error is None for r in results] == [True, True, False, False]
    assert "S999" in results[2].error
    s = score(results, load_key(key))
    assert s.per_change["J1"]["pairs"].f1 == 1.0
    assert s.pair_f1 == 1.0
    assert s.not_in_key == ["J3", "J4"]


def test_outputs_written(g, tmp_path):
    results = run(g, [ChangeRequest("X", "S006", "Unavailable")])
    paths = write_outputs(results, tmp_path / "out")
    rows = list(csv.DictReader(paths["csv"].open(encoding="utf-8")))
    assert len(rows) == 22
    data = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert data[0]["affected"][0]["path"]


# --- CLI ---------------------------------------------------------------------------------


def test_cli_analyze(capsys):
    assert main(["analyze", "S006", "Unavailable"]) == 0
    out = capsys.readouterr().out
    assert "22 component(s) exposed" in out
    assert "HIGH" in out


def test_cli_analyze_bad_component(capsys):
    assert main(["analyze", "S999", "Unavailable"]) == 1
    assert "unknown component" in capsys.readouterr().err


def test_cli_benchmark_on_practice_changes(tmp_path, capsys):
    assert main(["benchmark", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Changes run:      36" in out
    assert (tmp_path / "predictions.csv").is_file()
