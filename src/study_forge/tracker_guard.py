from __future__ import annotations
from datetime import datetime, timezone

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

def quarantine_corrupt_tracker(path: Path) -> Path | None:
    """Copy a corrupt tracker file to a same-directory .bak snapshot before repair."""
    target = Path(path)
    if not target.exists() or not target.is_file():
        return None

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = target.parent / f"{target.name}.{stamp}.bak"
    counter = 1
    while candidate.exists():
        candidate = target.parent / f"{target.name}.{stamp}.{counter}.bak"
        counter += 1

    candidate.write_bytes(target.read_bytes())
    return candidate

def prune_tracker_backups(data_dir: Path, keep: int = 5) -> list[Path]:
    """Delete oldest *.bak tracker snapshots in data_dir, keeping the newest `keep` files."""
    if keep < 0:
        raise ValueError("keep must be >= 0")

    target_dir = Path(data_dir)
    if not target_dir.exists() or not target_dir.is_dir():
        return []

    backups = sorted(
        (p for p in target_dir.glob("*.bak") if p.is_file()),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    removed: list[Path] = []
    for old_backup in backups[keep:]:
        old_backup.unlink()
        removed.append(old_backup)
    return removed

def list_tracker_backups(data_dir: Path, target_name: str = "attempts.json") -> list[Path]:
    """Return matching *.bak tracker snapshots in data_dir sorted newest-first."""
    target_dir = Path(data_dir)
    if not target_dir.exists() or not target_dir.is_dir():
        return []

    return sorted(
        (p for p in target_dir.glob(f"{target_name}.*.bak") if p.is_file()),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )


def restore_latest_backup(
    data_dir: Path,
    target_name: str = "attempts.json",
    validate_json: bool = True,
    require_list: bool = True,
) -> Path | None:
    """Restore the newest *.bak tracker snapshot into data_dir/target_name atomically.

    Returns the backup Path that was restored, or None if no matching backup exists.
    """
    import os
    import shutil

    target_dir = Path(data_dir)
    backups = list_tracker_backups(target_dir, target_name=target_name)
    if not backups:
        return None

    latest = backups[0]
    if validate_json:
        import json

        try:
            parsed = json.loads(latest.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Backup snapshot failed JSON validation: {latest.name}") from exc
        if require_list and (
            not isinstance(parsed, list)
            or any(not isinstance(item, dict) for item in parsed)
        ):
            raise ValueError(f"Backup snapshot failed schema validation (expected list of objects): {latest.name}")

    dest = target_dir / target_name
    tmp_dest = target_dir / f".{target_name}.restore.tmp"
    shutil.copy2(latest, tmp_dest)
    os.replace(tmp_dest, dest)
    return latest
