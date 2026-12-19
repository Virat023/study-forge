import ast
import json
import pathlib

from study_forge.doctor import run_doctor


def _extract_badge_helper():
    app_path = pathlib.Path(__file__).resolve().parents[1] / "app.py"
    src = app_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(app_path))
    fn_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "render_workspace_health_badge"),
        None,
    )
    assert fn_node is not None, "render_workspace_health_badge missing from app.py"

    mod_ast = ast.Module(body=[fn_node], type_ignores=[])
    namespace = {"run_doctor": run_doctor}
    exec(compile(mod_ast, str(app_path), "exec"), namespace)
    return namespace["render_workspace_health_badge"], src


def test_render_workspace_health_badge_healthy(tmp_path, monkeypatch):
    badge_fn, _ = _extract_badge_helper()
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))
    (data_dir / "attempts.json").write_text(
        json.dumps([{"topic": "OS", "score": 88.0}]),
        encoding="utf-8",
    )

    badge = badge_fn(data_dir)
    assert "Workspace OK" in badge
    assert "1 records" in badge


def test_app_exports_guard_symbols():
    _, src = _extract_badge_helper()
    assert "run_doctor" in src
    assert "resolve_safe_export_path" in src
