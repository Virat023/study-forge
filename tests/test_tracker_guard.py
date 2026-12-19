import json

from study_forge.tracker_guard import load_json_records_safely


def test_load_json_records_safely_missing_file(tmp_path):
    report = load_json_records_safely(tmp_path / "missing.json")
    assert report.records == []
    assert report.dropped_count == 0
    assert report.corrupt_file is False


def test_load_json_records_safely_filters_invalid_entries(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    target = data_dir / "attempts.json"
    target.write_text(
        json.dumps(
            [
                {"topic": "OS", "score": 72.0},
                {"score": 50.0},
                "corrupt-entry",
                {"topic": "DBMS", "score": 84.0},
            ]
        ),
        encoding="utf-8",
    )

    report = load_json_records_safely(target)
    assert report.corrupt_file is False
    assert report.dropped_count == 2
    assert [r["topic"] for r in report.records] == ["OS", "DBMS"]


def test_load_json_records_safely_corrupt_json(tmp_path):
    target = tmp_path / "attempts.json"
    target.write_text("{not-valid-json", encoding="utf-8")

    report = load_json_records_safely(target)
    assert report.corrupt_file is True
    assert report.records == []
    assert "Malformed JSON" in (report.error or "")

def test_quarantine_corrupt_tracker_stays_in_dir(tmp_path):
    from study_forge.tracker_guard import quarantine_corrupt_tracker

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    corrupt = data_dir / "attempts.json"
    corrupt.write_text("{broken-tracker", encoding="utf-8")

    snap = quarantine_corrupt_tracker(corrupt)
    assert snap is not None
    assert snap.parent == data_dir
    assert snap.suffix == ".bak"
    assert snap.read_text(encoding="utf-8") == "{broken-tracker"
    assert quarantine_corrupt_tracker(data_dir / "missing.json") is None

