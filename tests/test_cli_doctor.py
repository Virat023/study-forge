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
