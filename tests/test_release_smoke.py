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
