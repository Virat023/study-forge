import pathlib
import py_compile


def test_app_queue_due_only_toggle_guard():
    app_path = pathlib.Path("app.py")
    source = app_path.read_text(encoding="utf-8")

    assert "queue_due_only_toggle" in source
    assert "due_now" in source
    py_compile.compile(str(app_path), doraise=True)

def test_app_merged_pdf_filename_parity_guard():
    import pathlib
    import py_compile

    app_path = pathlib.Path("app.py")
    source = app_path.read_text(encoding="utf-8")
    assert "build_merged_pdf_filename" in source
    py_compile.compile(str(app_path), doraise=True)
