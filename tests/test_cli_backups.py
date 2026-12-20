import json
import os

from study_forge import cli


def test_cli_backups_empty_and_ordered_limit(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    rc_empty = cli.main(["backups", "--json"])
    empty_payload = json.loads(capsys.readouterr().out)
    assert rc_empty == 0
    assert empty_payload["count"] == 0

    older = data_dir / "attempts.json.20261220T000001Z.bak"
    newer = data_dir / "attempts.json.20261220T000002Z.bak"
    older.write_text("[]", encoding="utf-8")
    newer.write_text('[{"topic": "OS"}]', encoding="utf-8")
    os.utime(older, (1000, 1000))
    os.utime(newer, (2000, 2000))

    rc_limited = cli.main(["backups", "--limit", "1", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_limited == 0
    assert payload["count"] == 1
    assert payload["backups"][0]["name"] == newer.name
