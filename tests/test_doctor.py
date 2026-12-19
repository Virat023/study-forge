import json

from study_forge.doctor import run_doctor


def test_run_doctor_healthy_dir(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text(
        json.dumps([{"topic": "OS", "score": 80.0}]),
        encoding="utf-8",
    )

    report = run_doctor(data_dir)
    assert report.healthy is True
    assert report.tracker_records_count == 1
    assert report.tracker_dropped_count == 0
    assert report.to_dict()["data_dir_writable"] is True


def test_run_doctor_detects_corrupt_tracker(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "attempts.json").write_text("{broken", encoding="utf-8")

    report = run_doctor(data_dir)
    assert report.healthy is False
    assert report.tracker_corrupt is True
    assert "Malformed JSON" in (report.tracker_error or "")
