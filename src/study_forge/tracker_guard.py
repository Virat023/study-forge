from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TrackerLoadReport:
    records: list[dict[str, Any]]
    dropped_count: int
    corrupt_file: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "records": self.records,
            "dropped_count": self.dropped_count,
            "corrupt_file": self.corrupt_file,
            "error": self.error,
        }


def load_json_records_safely(path: Path) -> TrackerLoadReport:
    """Load a JSON list of attempt/session dicts without crashing on partial corruption."""
    if not path.exists():
        return TrackerLoadReport(records=[], dropped_count=0)

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return TrackerLoadReport(
            records=[],
            dropped_count=0,
            corrupt_file=True,
            error=f"Unable to read tracker file {path.name}: {exc}",
        )

    if not raw.strip():
        return TrackerLoadReport(records=[], dropped_count=0)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return TrackerLoadReport(
            records=[],
            dropped_count=0,
            corrupt_file=True,
            error=f"Malformed JSON in {path.name}: {exc}",
        )

    if not isinstance(data, list):
        return TrackerLoadReport(
            records=[],
            dropped_count=0,
            corrupt_file=True,
            error=f"Expected JSON list in {path.name}, got {type(data).__name__}",
        )

    valid: list[dict[str, Any]] = []
    dropped = 0
    for item in data:
        if isinstance(item, dict) and "topic" in item:
            valid.append(item)
        else:
            dropped += 1

    return TrackerLoadReport(records=valid, dropped_count=dropped)
