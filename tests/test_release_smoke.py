import json
import pathlib
import py_compile

from study_forge.doctor import run_doctor
from study_forge.ollama_guard import OllamaCallResult, call_ollama_with_fallback
from study_forge.pdf_export import build_merged_pdf_filename, resolve_safe_export_path
from study_forge.tracker_guard import load_json_records_safely


def test_v120_cross_layer_smoke(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    attempts = data_dir / "attempts.json"
    attempts.write_text(json.dumps([{"topic": "OS", "score": 78.0}]), encoding="utf-8")

    load_report = load_json_records_safely(attempts)
    assert load_report.to_dict()["corrupt_file"] is False

    doc = run_doctor(data_dir)
    assert doc.healthy is True

    ollama_res = call_ollama_with_fallback(lambda: "ok")
    assert isinstance(ollama_res, OllamaCallResult)
    assert ollama_res.to_dict()["ok"] is True

    filename = build_merged_pdf_filename("OS + CN Pack")
    resolved = resolve_safe_export_path(tmp_path / "exports", filename)
    assert resolved.suffix == ".pdf"

    py_compile.compile(str(pathlib.Path("app.py")), doraise=True)

def test_v122_streak_and_quarantine_matrix(tmp_path, monkeypatch, capsys):
    import json
    from study_forge import cli
    from study_forge.pdf_export import prepare_export_destination
    from study_forge.tracker import TopicMasteryRecord, compute_study_streak

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text("{broken-json", encoding="utf-8")

    rc = cli.main(["doctor", "--json", "--quarantine"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["tracker_corrupt"] is True
    assert payload["quarantine_backup"] is not None

    record = TopicMasteryRecord(
        topic="Deadlocks",
        attempts=1,
        best_score=85.0,
        last_score=85.0,
        average_score=85.0,
        updated_at="2026-12-19T00:00:00+00:00",
    )
    streak_model = compute_study_streak({"Deadlocks": record})
    streak_dict = compute_study_streak({"Deadlocks": {"updated_at": "2026-12-19T00:00:00+00:00"}})
    assert isinstance(streak_model, dict)
    assert isinstance(streak_dict, dict)
    assert streak_model["current_streak"] >= 0
    assert streak_dict["current_streak"] >= 0

    dest = prepare_export_destination(tmp_path / "exports", "../Deadlocks Pack")
    assert dest.parent == (tmp_path / "exports").resolve()
    assert dest.suffix == ".pdf"

def test_v123_backup_retention_and_export_smoke(tmp_path):
    import os
    from study_forge.pdf_export import prepare_export_destination
    from study_forge.tracker_guard import prune_tracker_backups, quarantine_corrupt_tracker

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    tracker = data_dir / "attempts.json"

    for i in range(4):
        tracker.write_text(f"{{corrupt-{i}", encoding="utf-8")
        snap = quarantine_corrupt_tracker(tracker)
        assert snap is not None
        os.utime(snap, (2000 + i, 2000 + i))

    removed = prune_tracker_backups(data_dir, keep=2)
    assert len(removed) == 2
    assert len(list(data_dir.glob("*.bak"))) == 2

    dest = prepare_export_destination(tmp_path / "exports", "../v1.23.0 Summary")
    assert dest.parent == (tmp_path / "exports").resolve()
    assert dest.suffix == ".pdf"

def test_v124_doctor_prune_and_export_matrix(tmp_path, monkeypatch, capsys):
    import json
    import os
    from study_forge import cli

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text("{bad-json", encoding="utf-8")

    for i in range(3):
        bak = data_dir / f"attempts.json.20261220T00000{i}Z.bak"
        bak.write_text(f"old-{i}", encoding="utf-8")
        os.utime(bak, (4000 + i, 4000 + i))

    rc_doc = cli.main(["doctor", "--json", "--quarantine", "--keep-backups", "2"])
    doc_payload = json.loads(capsys.readouterr().out)
    assert rc_doc == 0
    assert doc_payload["tracker_corrupt"] is True
    assert doc_payload["quarantine_backup"] is not None
    assert len(doc_payload["pruned_backups"]) == 2

    out_dir = tmp_path / "exports"
    rc_exp = cli.main(["export-check", "../OS Pack", "--out-dir", str(out_dir), "--json"])
    exp_payload = json.loads(capsys.readouterr().out)
    assert rc_exp == 0
    assert exp_payload["sanitized"] is True
    assert exp_payload["exists"] is False

    notes = pathlib.Path("RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "# StudyForge v1.23.0" in notes
    assert pathlib.Path(".gitattributes").exists()

def test_v125_full_recovery_lifecycle_smoke(tmp_path, monkeypatch, capsys):
    import json
    import os
    from study_forge import cli
    from study_forge.tracker_guard import (
        prune_tracker_backups,
        quarantine_corrupt_tracker,
        restore_latest_backup,
    )

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    tracker = data_dir / "attempts.json"

    # Seed valid snapshots, with the newest being healthy
    old_bak = data_dir / "attempts.json.20261220T000001Z.bak"
    old_bak.write_text('[{"topic": "Old", "score": 40.0}]', encoding="utf-8")
    os.utime(old_bak, (1000, 1000))

    good_bak = data_dir / "attempts.json.20261220T000002Z.bak"
    good_bak.write_text('[{"topic": "OS", "score": 92.0}]', encoding="utf-8")
    os.utime(good_bak, (2000, 2000))

    # Corrupt active tracker and confirm doctor --json --strict fails
    tracker.write_text("{corrupt-tracker", encoding="utf-8")
    rc_bad = cli.main(["doctor", "--json", "--strict"])
    bad_payload = json.loads(capsys.readouterr().out)
    assert rc_bad == 1
    assert bad_payload["healthy"] is False

    # Quarantine corrupt file, prune oldest backup, restore newest healthy snapshot
    snap = quarantine_corrupt_tracker(tracker)
    assert snap is not None
    os.utime(snap, (500, 500))  # ensure quarantine snapshot of bad file is oldest
    removed = prune_tracker_backups(data_dir, keep=2)
    assert snap in removed

    restored_from = restore_latest_backup(data_dir)
    assert restored_from == good_bak

    # Verify doctor --json --strict now passes cleanly
    rc_ok = cli.main(["doctor", "--json", "--strict"])
    ok_payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert ok_payload["healthy"] is True

def test_v126_restore_cli_and_validation_smoke(tmp_path, monkeypatch, capsys):
    import json
    from study_forge import cli

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    bad_bak = data_dir / "attempts.json.20261220T000001Z.bak"
    bad_bak.write_text("{corrupt", encoding="utf-8")
    rc_bad = cli.main(["restore", "--json"])
    assert rc_bad == 2
    assert json.loads(capsys.readouterr().out)["restored"] is False

    good_bak = data_dir / "attempts.json.20261220T000002Z.bak"
    good_bak.write_text('[{"topic": "CN", "score": 91.0}]', encoding="utf-8")

    rc_dry = cli.main(["restore", "--dry-run", "--json"])
    dry_payload = json.loads(capsys.readouterr().out)
    assert rc_dry == 0
    assert dry_payload["found"] is True

    rc_ok = cli.main(["restore", "--json"])
    ok_payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert ok_payload["restored"] is True

    rc_doc = cli.main(["doctor", "--json", "--strict"])
    assert rc_doc == 0
    assert json.loads(capsys.readouterr().out)["healthy"] is True

    notes = pathlib.Path("RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "# StudyForge v1.25.0" in notes

def test_v127_restore_safety_and_notes_smoke(tmp_path, monkeypatch, capsys):
    import json
    import os
    from study_forge import cli
    from study_forge.tracker_guard import list_tracker_backups

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    target = data_dir / "attempts.json"
    target.write_text('[{"topic": "Active", "score": 55.0}]', encoding="utf-8")

    old_bak = data_dir / "attempts.json.20261220T000001Z.bak"
    old_bak.write_text('[{"topic": "Older", "score": 40.0}]', encoding="utf-8")
    os.utime(old_bak, (1000, 1000))

    new_bak = data_dir / "attempts.json.20261220T000002Z.bak"
    new_bak.write_text('[{"topic": "DBMS", "score": 94.0}]', encoding="utf-8")
    os.utime(new_bak, (2000, 2000))

    assert list_tracker_backups(data_dir) == [new_bak, old_bak]

    rc_ok = cli.main(["restore", "--backup-current", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert payload["restored"] is True
    assert payload["previous_backup"] is not None
    assert target.read_text(encoding="utf-8") == '[{"topic": "DBMS", "score": 94.0}]'

    rc_doc = cli.main(["doctor", "--json", "--strict"])
    assert rc_doc == 0
    assert json.loads(capsys.readouterr().out)["healthy"] is True

    notes = pathlib.Path("RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "# StudyForge v1.26.0" in notes

def test_v128_backups_cli_and_schema_smoke(tmp_path, monkeypatch, capsys):
    import json
    import os
    from study_forge import cli

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    bad_shape = data_dir / "attempts.json.20261220T000001Z.bak"
    bad_shape.write_text('{"bad": "shape"}', encoding="utf-8")
    os.utime(bad_shape, (3000, 3000))

    rc_bad = cli.main(["restore", "--json"])
    assert rc_bad == 2
    assert json.loads(capsys.readouterr().out)["restored"] is False

    good_bak = data_dir / "attempts.json.20261220T000002Z.bak"
    good_bak.write_text('[{"topic": "OS", "score": 96.0}]', encoding="utf-8")
    os.utime(good_bak, (4000, 4000))

    rc_list = cli.main(["backups", "--limit", "1", "--json"])
    list_payload = json.loads(capsys.readouterr().out)
    assert rc_list == 0
    assert list_payload["count"] == 1
    assert list_payload["backups"][0]["name"] == good_bak.name

    target = data_dir / "attempts.json"
    target.write_text('[{"topic": "Current", "score": 50.0}]', encoding="utf-8")

    rc_ok = cli.main(["restore", "--backup-current", "--json"])
    ok_payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert ok_payload["restored"] is True
    assert ok_payload["previous_backup"] is not None

    rc_doc = cli.main(["doctor", "--json", "--strict"])
    assert rc_doc == 0
    assert json.loads(capsys.readouterr().out)["healthy"] is True

    notes = pathlib.Path("RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "# StudyForge v1.26.0" in notes

def test_v130_restore_from_and_tracker_smoke(tmp_path, monkeypatch, capsys):
    import json
    import os
    from datetime import datetime, timezone
    from study_forge import cli
    from study_forge.tracker import TopicMasteryRecord, compute_study_streak

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    older = data_dir / "attempts.json.20261220T000001Z.bak"
    newer = data_dir / "attempts.json.20261220T000002Z.bak"
    older.write_text('[{"topic": "OS", "score": 85.0}]', encoding="utf-8")
    newer.write_text('[{"topic": "DBMS", "score": 95.0}]', encoding="utf-8")
    os.utime(older, (1000, 1000))
    os.utime(newer, (2000, 2000))

    rc_dry = cli.main(["prune-backups", "--keep", "1", "--dry-run", "--json"])
    dry_payload = json.loads(capsys.readouterr().out)
    assert rc_dry == 0
    assert dry_payload["dry_run"] is True
    assert dry_payload["count"] == 1
    assert len(list(data_dir.glob("*.bak"))) == 2

    rc_from = cli.main(["restore", "--from", older.name, "--json"])
    from_payload = json.loads(capsys.readouterr().out)
    assert rc_from == 0
    assert from_payload["restored"] is True
    assert (data_dir / "attempts.json").read_text(encoding="utf-8") == '[{"topic": "OS", "score": 85.0}]'

    now_iso = datetime.now(timezone.utc).isoformat()
    rec = TopicMasteryRecord(
        topic="OS",
        attempts=2,
        best_score=90.0,
        last_score=85.0,
        average_score=87.5,
        updated_at=now_iso,
    )
    assert compute_study_streak({"OS": rec}) == compute_study_streak(
        {"OS": {"attempts": 2, "updated_at": now_iso}}
    )

    rc_doc = cli.main(["doctor", "--json", "--strict"])
    assert rc_doc == 0
    assert json.loads(capsys.readouterr().out)["healthy"] is True

    notes = pathlib.Path("RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "# StudyForge v1.29.0" in notes

