from pathlib import Path
import pymupdf
import pytest

from study_forge import cli
from study_forge.generator.pdf_export import export_markdown_to_pdf, export_markdown_to_pdf_bytes


def test_export_markdown_to_pdf_creates_readable_pdf(tmp_path: Path):
    out_pdf = tmp_path / "exports" / "summary.pdf"
    content = "# Operating Systems\n\nDeadlock prevention requires breaking one of the Coffman conditions."
    saved = export_markdown_to_pdf(content, out_pdf)
    assert saved.exists()
    assert saved.stat().st_size > 0

    doc = pymupdf.open(str(saved))
    try:
        assert len(doc) >= 1
        extracted = "\n".join(page.get_text("text") for page in doc)
        assert "Deadlock prevention" in extracted
    finally:
        doc.close()


def test_export_markdown_to_pdf_rejects_empty(tmp_path: Path):
    with pytest.raises(ValueError):
        export_markdown_to_pdf("   ", tmp_path / "empty.pdf")


def test_cli_generate_with_pdf_flag(tmp_path: Path, monkeypatch):
    doc_file = tmp_path / "notes.md"
    doc_file.write_text("# OS\nPaging maps virtual pages to physical frames.", encoding="utf-8")
    pdf_out = tmp_path / "out.pdf"

    monkeypatch.setattr(cli, "generate_concept_summary", lambda *args, **kwargs: "# OS Summary\nPaging maps virtual pages to physical frames.")
    rc = cli.main(["generate", str(doc_file), "--kind", "summary", "--topic", "Paging", "--pdf", str(pdf_out)])
    assert rc == 0
    assert pdf_out.exists()


def test_export_markdown_to_pdf_bytes_returns_valid_pdf_stream():
    pdf_bytes = export_markdown_to_pdf_bytes("# DBMS\n\nBCNF eliminates transitive dependencies.")
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 100

def test_render_merged_session_pdf_bytes():
    from study_forge.pdf_export import render_merged_session_pdf_bytes

    pdf_bytes = render_merged_session_pdf_bytes("CN Pack", "## TCP\nNotes")
    assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 100

def test_render_merged_session_pdf_bytes_empty_inputs():
    from study_forge.pdf_export import render_merged_session_pdf_bytes

    pdf_bytes = render_merged_session_pdf_bytes("   ", "")
    assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 100

def test_build_merged_pdf_filename():
    from study_forge.pdf_export import build_merged_pdf_filename

    assert build_merged_pdf_filename("OS & CN: Final Prep!") == "os-cn-final-prep.pdf"
    assert build_merged_pdf_filename("   ") == "combined-revision-pack.pdf"
    assert build_merged_pdf_filename("///") == "combined-revision-pack.pdf"

def test_build_merged_pdf_filename_length_guard():
    from study_forge.pdf_export import build_merged_pdf_filename

    long_title = " ".join(["OperatingSystems"] * 8)
    fname = build_merged_pdf_filename(long_title)
    assert fname.endswith(".pdf")
    stem = fname[:-4]
    assert len(stem) <= 64
    assert not stem.endswith("-")

def test_resolve_safe_export_path_traversal_guard(tmp_path):
    import pytest
    from study_forge.pdf_export import resolve_safe_export_path

    resolved = resolve_safe_export_path(tmp_path, "../nested\\report")
    assert resolved.parent == tmp_path.resolve()
    assert resolved.name == "report.pdf"

    with pytest.raises(ValueError):
        resolve_safe_export_path(tmp_path, "../../..")

def test_prepare_export_destination_guards_and_creates_dir(tmp_path):
    from study_forge.pdf_export import prepare_export_destination

    out_dir = tmp_path / "exports" / "nested"
    target = prepare_export_destination(out_dir, "../../OS + CN Pack")
    assert out_dir.exists()
    assert target.parent == out_dir.resolve()
    assert target.suffix == ".pdf"

