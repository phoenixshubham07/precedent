import json

from aftershock.cli import main


def test_summary_prints_counts(capsys):
    assert main(["summary"]) == 0
    assert json.loads(capsys.readouterr().out)["components"] == 60


def test_summary_bad_path_exits_nonzero(tmp_path, capsys):
    assert main(["summary", "--dataset", str(tmp_path / "missing.xlsx")]) == 1
    assert "dataset not found" in capsys.readouterr().err
