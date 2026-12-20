import json

from study_forge import cli


def test_cli_doctor_json_healthy(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text(
        json.dumps([{"topic": "OS", "score": 82.0}]),
        encoding="utf-8",
    )

    rc = cli.main(["doctor", "--json"])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""
    payload = json.loads(captured.out)
    assert payload["healthy"] is True
    assert payload["tracker_records_count"] == 1


def test_cli_doctor_text_corrupt_returns_nonzero(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text("{invalid-json", encoding="utf-8")

    rc = cli.main(["doctor"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "DEGRADED" in captured.out

def test_cli_doctor_quarantine_creates_backup(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text("{corrupt", encoding="utf-8")

    rc = cli.main(["doctor", "--json", "--quarantine"])
    captured = capsys.readouterr()
    assert rc == 0
    payload = json.loads(captured.out)
    assert payload["tracker_corrupt"] is True
    assert payload["quarantine_backup"] is not None
    backup_files = list(data_dir.glob("attempts.json.*.bak"))
    assert len(backup_files) == 1
    assert backup_files[0].read_text(encoding="utf-8") == "{corrupt"


def test_cli_doctor_quarantine_skips_healthy_tracker(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text(
        json.dumps([{"topic": "OS", "score": 90.0}]),
        encoding="utf-8",
    )

    rc = cli.main(["doctor", "--json", "--quarantine"])
    captured = capsys.readouterr()
    assert rc == 0
    payload = json.loads(captured.out)
    assert payload["healthy"] is True
    assert payload["quarantine_backup"] is None
    assert list(data_dir.glob("*.bak")) == []

def test_cli_doctor_keep_backups_prunes_oldest(tmp_path, monkeypatch, capsys):
    import os

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text(json.dumps([{"topic": "OS", "score": 90.0}]), encoding="utf-8")

    created = []
    for i in range(4):
        bak = data_dir / f"attempts.json.20261220T00000{i}Z.bak"
        bak.write_text(f"bak-{i}", encoding="utf-8")
        os.utime(bak, (3000 + i, 3000 + i))
        created.append(bak)

    rc = cli.main(["doctor", "--json", "--keep-backups", "2"])
    captured = capsys.readouterr()
    assert rc == 0
    payload = json.loads(captured.out)
    assert len(payload["pruned_backups"]) == 2
    assert len(list(data_dir.glob("*.bak"))) == 2
    assert created[2].exists() and created[3].exists()


def test_cli_doctor_keep_backups_rejects_negative(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    rc = cli.main(["doctor", "--keep-backups", "-1"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "--keep-backups must be >= 0" in captured.out

def test_cli_doctor_json_strict_exits_nonzero(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text("{corrupt-json", encoding="utf-8")

    rc_default = cli.main(["doctor", "--json"])
    payload_default = json.loads(capsys.readouterr().out)
    assert rc_default == 0
    assert payload_default["healthy"] is False

    rc_strict = cli.main(["doctor", "--json", "--strict"])
    payload_strict = json.loads(capsys.readouterr().out)
    assert rc_strict == 1
    assert payload_strict["healthy"] is False
