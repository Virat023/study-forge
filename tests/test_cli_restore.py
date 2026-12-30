import json

from study_forge import cli


def test_cli_restore_dry_run_and_apply(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    bak = data_dir / "attempts.json.20261220T000001Z.bak"
    bak.write_text('[{"topic": "OS", "score": 88.0}]', encoding="utf-8")

    rc_dry = cli.main(["restore", "--dry-run", "--json"])
    dry_payload = json.loads(capsys.readouterr().out)
    assert rc_dry == 0
    assert dry_payload["found"] is True
    assert not (data_dir / "attempts.json").exists()

    rc_ok = cli.main(["restore", "--json"])
    ok_payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert ok_payload["restored"] is True
    assert (data_dir / "attempts.json").read_text(encoding="utf-8") == '[{"topic": "OS", "score": 88.0}]'


def test_cli_restore_missing_and_invalid_json(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    rc_miss = cli.main(["restore", "--json"])
    miss_payload = json.loads(capsys.readouterr().out)
    assert rc_miss == 1
    assert miss_payload["restored"] is False

    bad_bak = data_dir / "attempts.json.20261220T000002Z.bak"
    bad_bak.write_text("{corrupt", encoding="utf-8")

    rc_bad = cli.main(["restore", "--json"])
    bad_payload = json.loads(capsys.readouterr().out)
    assert rc_bad == 2
    assert bad_payload["restored"] is False

def test_cli_restore_backup_current_saves_previous(tmp_path, monkeypatch, capsys):
    import os

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    target = data_dir / "attempts.json"
    target.write_text('[{"topic": "Current", "score": 50.0}]', encoding="utf-8")

    bak = data_dir / "attempts.json.20261220T000001Z.bak"
    bak.write_text('[{"topic": "Backup", "score": 95.0}]', encoding="utf-8")
    os.utime(bak, (1000, 1000))

    rc_dry = cli.main(["restore", "--backup-current", "--dry-run", "--json"])
    assert rc_dry == 0
    assert json.loads(capsys.readouterr().out)["found"] is True
    assert len(list(data_dir.glob("*.bak"))) == 1

    rc_ok = cli.main(["restore", "--backup-current", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert payload["restored"] is True
    assert payload["previous_backup"] is not None
    assert target.read_text(encoding="utf-8") == '[{"topic": "Backup", "score": 95.0}]'

def test_cli_restore_no_schema_check_opt_out(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    bak = data_dir / "attempts.json.20261220T000001Z.bak"
    bak.write_text('{"legacy": true}', encoding="utf-8")

    rc_rejected = cli.main(["restore", "--json"])
    assert rc_rejected == 2
    assert json.loads(capsys.readouterr().out)["restored"] is False

    rc_ok = cli.main(["restore", "--no-schema-check", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert payload["restored"] is True
    assert (data_dir / "attempts.json").read_text(encoding="utf-8") == '{"legacy": true}'

def test_cli_restore_from_specific_snapshot_and_guards(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    older = data_dir / "attempts.json.20261220T000001Z.bak"
    newer = data_dir / "attempts.json.20261220T000002Z.bak"
    older.write_text('[{"topic": "OS", "score": 82.0}]', encoding="utf-8")
    newer.write_text('[{"topic": "DBMS", "score": 95.0}]', encoding="utf-8")

    rc_ok = cli.main(["restore", "--from", older.name, "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert payload["restored"] is True
    source_key = next((k for k in ("source_backup", "restored_from", "backup", "source") if k in payload), None)
    assert source_key is not None, f"Unexpected restore payload keys: {list(payload.keys())}"
    assert str(payload[source_key]).endswith(older.name)
    assert (data_dir / "attempts.json").read_text(encoding="utf-8") == '[{"topic": "OS", "score": 82.0}]'

    rc_missing = cli.main(["restore", "--from", "missing.bak", "--json"])
    assert rc_missing == 2
    assert json.loads(capsys.readouterr().out)["restored"] is False

    rc_traversal = cli.main(["restore", "--from", "../outside.bak", "--json"])
    assert rc_traversal == 2
    assert json.loads(capsys.readouterr().out)["restored"] is False
