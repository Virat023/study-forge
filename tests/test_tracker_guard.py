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
