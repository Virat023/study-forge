from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from study_forge.tracker_guard import load_json_records_safely


@dataclass(frozen=True)
class DoctorReport:
    data_dir: str
    data_dir_writable: bool
    tracker_file: str
    tracker_corrupt: bool
    tracker_records_count: int
    tracker_dropped_count: int
    tracker_error: str | None = None

    @property
    def healthy(self) -> bool:
        return self.data_dir_writable and not self.tracker_corrupt

    def to_dict(self) -> dict[str, Any]:
        return {
            "healthy": self.healthy,
            "data_dir": self.data_dir,
            "data_dir_writable": self.data_dir_writable,
            "tracker_file": self.tracker_file,
            "tracker_corrupt": self.tracker_corrupt,
            "tracker_records_count": self.tracker_records_count,
            "tracker_dropped_count": self.tracker_dropped_count,
            "tracker_error": self.tracker_error,
        }


def run_doctor(data_dir: Path, tracker_filename: str = "attempts.json") -> DoctorReport:
    """Inspect local StudyForge data directory writability and tracker JSON health."""
    resolved_dir = Path(data_dir)
    writable = False
    try:
        resolved_dir.mkdir(parents=True, exist_ok=True)
        probe = resolved_dir / ".doctor_probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        writable = os.access(resolved_dir, os.W_OK)
    except OSError:
        writable = False

    tracker_path = resolved_dir / tracker_filename
    report = load_json_records_safely(tracker_path)

    return DoctorReport(
        data_dir=str(resolved_dir),
        data_dir_writable=writable,
        tracker_file=str(tracker_path),
        tracker_corrupt=report.corrupt_file,
        tracker_records_count=len(report.records),
        tracker_dropped_count=report.dropped_count,
        tracker_error=report.error,
    )
