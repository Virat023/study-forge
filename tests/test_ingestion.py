from pathlib import Path
import fitz
import pytest

from study_forge.ingestion.document_loader import load_document


def test_load_markdown_preserves_sections(tmp_path: Path):
    md_file = tmp_path / "networks_notes.md"
    md_file.write_text(
        "# Unit 2: Data Link Layer\n\n"
        "Sliding window protocols control frame flow.\n\n"
        "## Error Detection\n\n"
        "CRC uses polynomial division over GF(2).\n",
        encoding="utf-8",
    )

    doc = load_document(md_file)
    assert doc.file_type == "md"
    assert len(doc.chunks) == 2
    assert doc.chunks[0].section_title == "Unit 2: Data Link Layer"
    assert doc.chunks[1].section_title == "Error Detection"


def test_load_txt_document(tmp_path: Path):
    txt_file = tmp_path / "os_scheduling.txt"
    txt_file.write_text(
        "Round robin scheduling assigns a fixed time quantum to each ready process.",
        encoding="utf-8",
    )

    doc = load_document(txt_file)
    assert doc.file_type == "txt"
    assert len(doc.chunks) == 1
    assert "time quantum" in doc.chunks[0].text


def test_load_pdf_extracts_pages_and_numbers(tmp_path: Path):
    pdf_file = tmp_path / "sample_lecture.pdf"
    pdf = fitz.open()
    page1 = pdf.new_page()
    page1.insert_text((72, 72), "TCP Congestion Control\nSlow start doubles cwnd per RTT.")
    page2 = pdf.new_page()
    page2.insert_text((72, 72), "Congestion Avoidance\nAdditive increase grows cwnd linearly.")
    pdf.save(pdf_file)
    pdf.close()

    doc = load_document(pdf_file)
    assert doc.file_type == "pdf"
    assert doc.page_count == 2
    assert [c.page_number for c in doc.chunks] == [1, 2]
    assert "Slow start" in doc.chunks[0].text


def test_load_document_errors_on_missing_or_unsupported(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_document(tmp_path / "does_not_exist.pdf")

    bad_file = tmp_path / "notes.docx"
    bad_file.write_text("dummy", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported file type"):
        load_document(bad_file)
