"""Load and validate the PS-04 participant workbook.

The workbook is the single source of input data. Loading fails loudly on
schema problems (missing sheets or columns, dangling component references)
so that bad data never reaches the analysis layers.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl

DEFAULT_DATASET = Path("data/raw/PS04_Before_It_Breaks.xlsx")
DATASET_ENV_VAR = "AFTERSHOCK_DATASET"

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "Components": (
        "component_id",
        "name",
        "domain",
        "type",
        "criticality",
        "version",
        "owner",
    ),
    "Dependencies": (
        "edge_id",
        "consumer_id",
        "provider_id",
        "contract_type",
        "strength",
        "evidence",
    ),
    "Telemetry": (
        "observation_id",
        "timestamp",
        "consumer_id",
        "provider_id",
        "calls",
        "status",
        "latency_ms",
    ),
    "Changes": ("change_id", "component_id", "change_type", "description", "urgency"),
    "Rules": ("rule", "description"),
}

Row = dict[str, Any]


class DatasetError(ValueError):
    """Raised when the workbook is missing or does not match the expected schema."""


@dataclass(frozen=True)
class Dataset:
    components: list[Row]
    dependencies: list[Row]
    telemetry: list[Row]
    changes: list[Row]
    rules: list[Row]

    def summary(self) -> dict[str, int]:
        return {
            "components": len(self.components),
            "dependencies": len(self.dependencies),
            "telemetry": len(self.telemetry),
            "changes": len(self.changes),
            "rules": len(self.rules),
        }


def resolve_path(path: str | os.PathLike[str] | None = None) -> Path:
    """Explicit argument, then $AFTERSHOCK_DATASET, then the repo default."""
    if path is not None:
        return Path(path)
    return Path(os.environ.get(DATASET_ENV_VAR, DEFAULT_DATASET))


def _read_sheet(workbook: Any, sheet: str) -> list[Row]:
    if sheet not in workbook.sheetnames:
        raise DatasetError(f"missing sheet: {sheet}")
    rows = list(workbook[sheet].iter_rows(values_only=True))
    if not rows:
        raise DatasetError(f"sheet is empty: {sheet}")
    header = tuple(str(h).strip() if h is not None else "" for h in rows[0])
    missing = [c for c in REQUIRED_COLUMNS[sheet] if c not in header]
    if missing:
        raise DatasetError(f"sheet {sheet} is missing columns: {missing}")
    return [
        dict(zip(header, values, strict=False))
        for values in rows[1:]
        if any(v is not None for v in values)
    ]


def _check_references(ds: Dataset) -> None:
    known = {c["component_id"] for c in ds.components}
    if len(known) != len(ds.components):
        raise DatasetError("duplicate component_id in Components")
    for sheet, rows, cols in (
        ("Dependencies", ds.dependencies, ("consumer_id", "provider_id")),
        ("Telemetry", ds.telemetry, ("consumer_id", "provider_id")),
        ("Changes", ds.changes, ("component_id",)),
    ):
        for row in rows:
            for col in cols:
                if row[col] not in known:
                    raise DatasetError(f"{sheet} references unknown component {row[col]!r}")


def load_dataset(path: str | os.PathLike[str] | None = None) -> Dataset:
    resolved = resolve_path(path)
    if not resolved.is_file():
        raise DatasetError(f"dataset not found: {resolved}")
    workbook = openpyxl.load_workbook(resolved, read_only=True, data_only=True)
    try:
        ds = Dataset(**{name.lower(): _read_sheet(workbook, name) for name in REQUIRED_COLUMNS})
    finally:
        workbook.close()
    _check_references(ds)
    return ds
