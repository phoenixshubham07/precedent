"""Batch evaluation: run a set of changes, export results, score against a key.

Scoring follows the competition protocol: precision, recall and F1 over sets of
(component_id, risk) pairs per change, with two empty sets scored as correct.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean
from typing import Any

import openpyxl

from aftershock.data import DatasetError
from aftershock.engine import ChangeAnalysis, analyze
from aftershock.graph import DependencyGraph
from aftershock.model import ChangeTypeError, RuleConfig, UnknownComponentError

CHANGE_COLUMNS = ("change_id", "component_id", "change_type")
KEY_COMPONENT_ALIASES = ("component_id", "affected_component", "affected_component_id")
KEY_RISK_ALIASES = ("risk", "risk_level", "expected_risk", "risk_label")

Pair = tuple[str, str]


@dataclass(frozen=True)
class ChangeRequest:
    change_id: str
    component_id: str
    change_type: str


@dataclass(frozen=True)
class ChangeResult:
    request: ChangeRequest
    analysis: ChangeAnalysis | None = None
    error: str | None = None

    def pairs(self) -> set[Pair]:
        return self.analysis.pairs() if self.analysis else set()


@dataclass(frozen=True)
class Metrics:
    precision: float
    recall: float
    f1: float


@dataclass
class Score:
    per_change: dict[str, dict[str, Metrics]] = field(default_factory=dict)
    missing_predictions: list[str] = field(default_factory=list)
    not_in_key: list[str] = field(default_factory=list)

    @property
    def pair_f1(self) -> float:
        return mean(m["pairs"].f1 for m in self.per_change.values()) if self.per_change else 0.0

    @property
    def component_f1(self) -> float:
        values = [m["components"].f1 for m in self.per_change.values()]
        return mean(values) if values else 0.0


# --- loading -----------------------------------------------------------------------------


def _table_from_file(path: Path, required: Sequence[str], prefer_sheet: str) -> list[dict]:
    if not path.is_file():
        raise DatasetError(f"file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = [{(k or "").strip(): v for k, v in r.items()} for r in csv.DictReader(fh)]
        header = set(rows[0]) if rows else set()
        if rows and not set(required) <= header:
            raise DatasetError(f"{path.name} is missing columns: {sorted(set(required) - header)}")
        return rows
    if suffix in {".xlsx", ".xlsm"}:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            names = sorted(wb.sheetnames, key=lambda n: n != prefer_sheet)
            for name in names:
                raw = list(wb[name].iter_rows(values_only=True))
                if not raw:
                    continue
                header = [str(h).strip() if h is not None else "" for h in raw[0]]
                if set(required) <= set(header):
                    return [dict(zip(header, r, strict=False)) for r in raw[1:]]
        finally:
            wb.close()
        raise DatasetError(f"no sheet in {path.name} has columns {list(required)}")
    raise DatasetError(f"unsupported file type {suffix!r}; use .xlsx or .csv")


def _clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def requests_from_rows(rows: Iterable[Mapping[str, Any]]) -> list[ChangeRequest]:
    out = []
    for r in rows:
        change_id = _clean(r.get("change_id"))
        if change_id:
            out.append(
                ChangeRequest(
                    change_id, _clean(r.get("component_id")), _clean(r.get("change_type"))
                )
            )
    return out


def load_changes(path: str | Path) -> list[ChangeRequest]:
    return requests_from_rows(_table_from_file(Path(path), CHANGE_COLUMNS, "Changes"))


def load_key(path: str | Path) -> dict[str, set[Pair]]:
    """Answer key: one row per (change_id, component, risk). A row with a blank
    component means the change is expected to affect nothing."""
    rows = _table_from_file(Path(path), ("change_id",), "Key")
    if not rows:
        return {}
    header = set(rows[0])
    comp_col = next((c for c in KEY_COMPONENT_ALIASES if c in header), None)
    risk_col = next((c for c in KEY_RISK_ALIASES if c in header), None)
    if comp_col is None or risk_col is None:
        raise DatasetError(
            f"key needs a component column {KEY_COMPONENT_ALIASES} "
            f"and a risk column {KEY_RISK_ALIASES}"
        )
    key: dict[str, set[Pair]] = {}
    for r in rows:
        change_id = _clean(r.get("change_id"))
        if not change_id:
            continue
        pairs = key.setdefault(change_id, set())
        comp, risk = _clean(r.get(comp_col)), _clean(r.get(risk_col))
        if comp:
            pairs.add((comp, risk.title()))
    return key


# --- running -----------------------------------------------------------------------------


def run(
    graph: DependencyGraph, requests: Iterable[ChangeRequest], config: RuleConfig | None = None
) -> list[ChangeResult]:
    results = []
    for req in requests:
        try:
            results.append(
                ChangeResult(req, analyze(graph, req.component_id, req.change_type, config))
            )
        except (UnknownComponentError, ChangeTypeError) as exc:
            results.append(ChangeResult(req, error=str(exc)))
    return results


def to_rows(results: Iterable[ChangeResult]) -> list[dict[str, Any]]:
    """Flat rows for CSV. A change with no impact still gets one row (blank component)."""
    rows = []
    for res in results:
        base = {
            "change_id": res.request.change_id,
            "root_component_id": res.request.component_id,
            "change_type": res.request.change_type,
        }
        if res.error:
            rows.append({**base, "status": "error", "error": res.error})
            continue
        assert res.analysis is not None
        if not res.analysis.impacts:
            rows.append({**base, "status": "no_impact"})
        for imp in res.analysis.impacts:
            rows.append(
                {
                    **base,
                    "status": "ok",
                    "component_id": imp.component_id,
                    "risk": imp.risk.value,
                    "hops": imp.hops,
                    "dependency": "direct"
                    if imp.direct
                    else ("root" if not imp.hops else "indirect"),
                    "path": " > ".join(e.edge_id for e in imp.path),
                }
            )
    return rows


ROW_FIELDS = [
    "change_id",
    "root_component_id",
    "change_type",
    "status",
    "component_id",
    "risk",
    "hops",
    "dependency",
    "path",
    "error",
]


def to_json(results: Iterable[ChangeResult]) -> list[dict[str, Any]]:
    out = []
    for res in results:
        item: dict[str, Any] = {
            "change_id": res.request.change_id,
            "component_id": res.request.component_id,
            "change_type": res.request.change_type,
        }
        if res.error:
            item["error"] = res.error
        else:
            assert res.analysis is not None
            item["affected"] = [
                {
                    "component_id": i.component_id,
                    "risk": i.risk.value,
                    "hops": i.hops,
                    "path": [e.edge_id for e in i.path],
                }
                for i in res.analysis.impacts
            ]
        out.append(item)
    return out


def write_outputs(results: Sequence[ChangeResult], out_dir: str | Path) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = out / "predictions.csv", out / "predictions.json"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=ROW_FIELDS)
        writer.writeheader()
        writer.writerows(to_rows(results))
    json_path.write_text(json.dumps(to_json(results), indent=2), encoding="utf-8")
    return {"csv": csv_path, "json": json_path}


# --- scoring -----------------------------------------------------------------------------


def prf(predicted: set, expected: set) -> Metrics:
    if not predicted and not expected:
        return Metrics(1.0, 1.0, 1.0)
    tp = len(predicted & expected)
    p = tp / len(predicted) if predicted else 0.0
    r = tp / len(expected) if expected else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return Metrics(p, r, f1)


def score(results: Iterable[ChangeResult], key: Mapping[str, set[Pair]]) -> Score:
    by_id = {r.request.change_id: r for r in results}
    s = Score()
    for change_id, expected in key.items():
        res = by_id.get(change_id)
        if res is None:
            s.missing_predictions.append(change_id)
        predicted = res.pairs() if res else set()
        s.per_change[change_id] = {
            "pairs": prf(predicted, expected),
            "components": prf({c for c, _ in predicted}, {c for c, _ in expected}),
        }
    s.not_in_key = sorted(set(by_id) - set(key))
    return s
