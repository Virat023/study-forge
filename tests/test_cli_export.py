import json
import pathlib

from study_forge import cli


def test_cli_export_check_sanitizes_traversal(tmp_path, capsys):
    out_dir = tmp_path / "exports"
    rc = cli.main(["export-check", "../../OS + CN Pack", "--out-dir", str(out_dir), "--json"])
    captured = capsys.readouterr()
    assert rc == 0
    payload = json.loads(captured.out)
    resolved = pathlib.Path(payload["resolved_path"])
    assert resolved.parent == out_dir.resolve()
    assert resolved.suffix == ".pdf"


def test_cli_export_check_text_output(tmp_path, capsys):
    out_dir = tmp_path / "exports"
    rc = cli.main(["export-check", "Deadlocks Notes", "--out-dir", str(out_dir)])
    captured = capsys.readouterr()
    assert rc == 0
    assert "[OK]" in captured.out
    assert ".pdf" in captured.out

def test_cli_export_check_reports_exists_and_sanitized(tmp_path, capsys):
    out_dir = tmp_path / "exports"
    rc_first = cli.main(["export-check", "..\\Windows\\OS Notes", "--out-dir", str(out_dir), "--json"])
    payload_first = json.loads(capsys.readouterr().out)
    assert rc_first == 0
    assert payload_first["exists"] is False
    assert payload_first["sanitized"] is True

    resolved = pathlib.Path(payload_first["resolved_path"])
    resolved.write_bytes(b"%PDF-1.4")

    rc_second = cli.main(["export-check", "..\\Windows\\OS Notes", "--out-dir", str(out_dir), "--json"])
    payload_second = json.loads(capsys.readouterr().out)
    assert rc_second == 0
    assert payload_second["exists"] is True
    assert payload_second["sanitized"] is True
