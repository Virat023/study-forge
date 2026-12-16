from pathlib import Path
import fitz

from study_forge import cli


def _make_sample_pdf(path: Path) -> Path:
    pdf = fitz.open()
    for idx, topic_text in enumerate(
        [
            "Unit 1: Process Scheduling\nRound robin uses a time quantum.",
            "Unit 2: Deadlocks\nBanker algorithm checks safe sequences.",
            "Unit 3: Virtual Memory\nPaging eliminates external fragmentation.",
        ],
        start=1,
    ):
        page = pdf.new_page()
        page.insert_text((72, 72), f"Page {idx}\n{topic_text}")
    pdf.save(path)
    pdf.close()
    return path


def test_cli_ingest_with_pages_syllabus_and_extra_files(tmp_path: Path, capsys):
    pdf_path = _make_sample_pdf(tmp_path / "os_unit.pdf")
    extra_md = tmp_path / "deadlock_extra.md"
    extra_md.write_text("# Deadlocks Extra\n\nResource allocation graphs detect cycles.\n", encoding="utf-8")

    exit_code = cli.main(
        [
            "ingest",
            str(pdf_path),
            "--extra-files",
            str(extra_md),
            "--pages",
            "1-2",
            "--syllabus",
            "Deadlocks",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "os_unit.pdf, deadlock_extra.md" in captured.out
    assert "chunks=2" in captured.out
    assert "Page 2" in captured.out
    assert "Deadlocks Extra" in captured.out


def test_cli_ingest_out_of_range_page_returns_nonzero(tmp_path: Path, capsys):
    pdf_path = _make_sample_pdf(tmp_path / "short.pdf")

    exit_code = cli.main(["ingest", str(pdf_path), "--pages", "1-9"])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "exceed total pages" in captured.err


def test_cli_generate_summary_passes_scoped_document(tmp_path: Path, monkeypatch, capsys):
    pdf_path = _make_sample_pdf(tmp_path / "os_unit.pdf")
    out_md = tmp_path / "out" / "deadlocks.md"
    captured_context: list[str] = []

    def fake_summary(doc, *, topic, model=None, temperature=None, settings=None):
        captured_context.append(doc.full_text)
        return f"# {topic}\n\nGrounded summary from {len(doc.chunks)} chunk(s)."

    monkeypatch.setattr(cli, "generate_concept_summary", fake_summary)

    exit_code = cli.main(
        [
            "generate",
            str(pdf_path),
            "--kind",
            "summary",
            "--topic",
            "Deadlocks",
            "--pages",
            "2",
            "--syllabus",
            "Banker algorithm",
            "--output",
            str(out_md),
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Saved summary" in captured.out
    assert out_md.exists()
    assert "Grounded summary from 1 chunk(s)." in out_md.read_text(encoding="utf-8")
    assert len(captured_context) == 1
    assert "Banker algorithm" in captured_context[0]
    assert "Virtual Memory" not in captured_context[0]
