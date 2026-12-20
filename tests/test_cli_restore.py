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
