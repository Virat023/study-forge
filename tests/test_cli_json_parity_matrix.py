import json

import pytest

from study_forge import cli
from study_forge.config import Settings
from study_forge.tracker import record_attempt


@pytest.mark.parametrize(
    "argv",
    [
        ["plan", "--threshold", "75", "--limit", "2", "--json"],
        ["queue", "--limit", "2", "--json"],
        ["queue", "--due-only", "--json"],
        ["sessions", "--json"],
    ],
)
def test_cli_json_parity_empty_and_seeded(tmp_path, monkeypatch, capsys, argv):
    cfg = Settings(data_dir=tmp_path / "data")
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(cfg.data_dir))

    for topic, score in [("OS", 42.0), ("CN", 54.0), ("DBMS", 61.0)]:
        record_attempt(topic, score, settings=cfg)

    rc = cli.main(argv)
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""

    parsed = json.loads(captured.out)
    assert isinstance(parsed, list)
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])
        assert len(parsed) <= limit
