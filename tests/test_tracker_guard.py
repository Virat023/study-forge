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

def test_prune_tracker_backups_keeps_newest(tmp_path):
    import os
    from study_forge.tracker_guard import prune_tracker_backups

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    created = []
    for i in range(4):
        p = data_dir / f"attempts.json.20261220T00000{i}Z.bak"
        p.write_text(f"backup-{i}", encoding="utf-8")
        os.utime(p, (1000 + i, 1000 + i))
        created.append(p)

    # Non-backup file must never be touched
    attempts = data_dir / "attempts.json"
    attempts.write_text("[]", encoding="utf-8")

    removed = prune_tracker_backups(data_dir, keep=2)
    assert removed == [created[1], created[0]]
    assert not created[0].exists()
    assert not created[1].exists()
    assert created[2].exists()
    assert created[3].exists()
    assert attempts.exists()

def test_restore_latest_backup_restores_newest(tmp_path):
    import os
    from study_forge.tracker_guard import restore_latest_backup

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / "attempts.json"
    target.write_text("{corrupt", encoding="utf-8")

    old_bak = data_dir / "attempts.json.20261220T000001Z.bak"
    old_bak.write_text('[{"topic": "Old", "score": 50.0}]', encoding="utf-8")
    os.utime(old_bak, (1000, 1000))

    new_bak = data_dir / "attempts.json.20261220T000002Z.bak"
    new_bak.write_text('[{"topic": "OS", "score": 95.0}]', encoding="utf-8")
    os.utime(new_bak, (2000, 2000))

    unrelated = data_dir / "notes.txt"
    unrelated.write_text("keep me", encoding="utf-8")

    restored_from = restore_latest_backup(data_dir)
    assert restored_from == new_bak
    assert target.read_text(encoding="utf-8") == '[{"topic": "OS", "score": 95.0}]'
    assert unrelated.read_text(encoding="utf-8") == "keep me"


def test_restore_latest_backup_returns_none_when_empty(tmp_path):
    from study_forge.tracker_guard import restore_latest_backup

    data_dir = tmp_path / "empty_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    assert restore_latest_backup(data_dir) is None

def test_restore_latest_backup_rejects_corrupt_json(tmp_path):
    import pytest
    from study_forge.tracker_guard import restore_latest_backup

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    bad_bak = data_dir / "attempts.json.20261220T000001Z.bak"
    bad_bak.write_text("{not-valid-json", encoding="utf-8")

    with pytest.raises(ValueError, match="JSON validation"):
        restore_latest_backup(data_dir)

    restored_from = restore_latest_backup(data_dir, validate_json=False)
    assert restored_from == bad_bak
    assert (data_dir / "attempts.json").read_text(encoding="utf-8") == "{not-valid-json"

def test_list_tracker_backups_ordering_and_filtering(tmp_path):
    import os
    from study_forge.tracker_guard import list_tracker_backups

    missing_dir = tmp_path / "does_not_exist"
    assert list_tracker_backups(missing_dir) == []

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    older = data_dir / "attempts.json.20261220T000001Z.bak"
    newer = data_dir / "attempts.json.20261220T000002Z.bak"
    other = data_dir / "notes.txt.20261220T000003Z.bak"
    older.write_text("old", encoding="utf-8")
    newer.write_text("new", encoding="utf-8")
    other.write_text("other", encoding="utf-8")
    os.utime(older, (1000, 1000))
    os.utime(newer, (2000, 2000))
    os.utime(other, (3000, 3000))

    found = list_tracker_backups(data_dir)
    assert found == [newer, older]

def test_restore_latest_backup_rejects_non_list_schema(tmp_path):
    import pytest
    from study_forge.tracker_guard import restore_latest_backup

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    bad_shape_bak = data_dir / "attempts.json.20261220T000001Z.bak"
    bad_shape_bak.write_text('{"topic": "OS"}', encoding="utf-8")

    with pytest.raises(ValueError, match="schema validation"):
        restore_latest_backup(data_dir)

    restored = restore_latest_backup(data_dir, require_list=False)
    assert restored == bad_shape_bak
    assert (data_dir / "attempts.json").read_text(encoding="utf-8") == '{"topic": "OS"}'
