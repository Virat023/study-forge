import json
import os

from study_forge import cli


def test_cli_prune_backups_dry_run_and_apply(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    for idx in range(4):
        bak = data_dir / f"attempts.json.20261220T00000{idx}Z.bak"
        bak.write_text(f"snap-{idx}", encoding="utf-8")
        os.utime(bak, (1000 + idx, 1000 + idx))

    rc_dry = cli.main(["prune-backups", "--keep", "2", "--dry-run", "--json"])
    dry_payload = json.loads(capsys.readouterr().out)
    assert rc_dry == 0
    assert dry_payload["dry_run"] is True
    assert dry_payload["count"] == 2
    assert len(list(data_dir.glob("*.bak"))) == 4

    rc_apply = cli.main(["prune-backups", "--keep", "2", "--json"])
    apply_payload = json.loads(capsys.readouterr().out)
    assert rc_apply == 0
    assert apply_payload["dry_run"] is False
    assert apply_payload["count"] == 2
    assert len(list(data_dir.glob("*.bak"))) == 2
