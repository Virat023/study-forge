from pathlib import Path
import pymupdf

from study_forge import cli


def _make_sample_pdf(path: Path) -> Path:
    pdf = pymupdf.open()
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

def test_cli_evaluate_with_scoped_file_and_record(tmp_path: Path, monkeypatch, capsys):
    from study_forge.config import Settings
    from study_forge.evaluation.answer_evaluator import AnswerEvaluation
    from study_forge.tracker import load_mastery

    pdf_path = _make_sample_pdf(tmp_path / "os_unit.pdf")
    test_settings = Settings(data_dir=tmp_path)
    captured_docs: list[str] = []

    def fake_evaluate(
        question,
        student_answer,
        *,
        topic="General Revision",
        max_marks=10.0,
        model_answer="",
        document=None,
        model=None,
        temperature=None,
        settings=None,
        max_chars=12000,
    ):
        captured_docs.append(document.full_text if document is not None else "")
        return AnswerEvaluation(
            topic=topic,
            question=question,
            score_pct=85.0,
            awarded_marks=8.5,
            max_marks=max_marks,
            verdict="Strong",
            missing_points=[],
            corrections="",
            improved_answer="Banker algorithm checks safe state before granting resources.",
        )

    monkeypatch.setattr(cli, "get_settings", lambda: test_settings)
    monkeypatch.setattr(cli, "evaluate_answer", fake_evaluate)

    exit_code = cli.main(
        [
            "evaluate",
            "--topic",
            "Deadlocks",
            "--question",
            "How does Banker's algorithm prevent unsafe states?",
            "--answer",
            "It checks whether allocating resources leaves a safe sequence.",
            "--file",
            str(pdf_path),
            "--pages",
            "2",
            "--syllabus",
            "Banker algorithm",
            "--max-marks",
            "10",
            "--record",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "85.0% (8.5/10.0)" in captured.out
    assert "Recorded 85.0% for 'Deadlocks'." in captured.out
    assert len(captured_docs) == 1
    assert "Banker algorithm" in captured_docs[0]
    assert "Virtual Memory" not in captured_docs[0]

    records = load_mastery(settings=test_settings)
    assert "Deadlocks" in records
    assert records["Deadlocks"].last_score == 85.0

def test_cli_mastery_daily_goal_summary(tmp_path, monkeypatch, capsys):
    from study_forge import cli
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(tmp_path / "data"))
    rc = cli.main(["mastery", "--daily-goal", "3"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Streak:" in out and "0/3 attempts" in out

def test_cli_queue_due_only_flag(tmp_path, monkeypatch, capsys):
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.tracker import record_attempt

    cfg = Settings(data_dir=tmp_path / "data")
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(cfg.data_dir))
    record_attempt("COA", 45.0, settings=cfg)

    rc = cli.main(["queue", "--due-only"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "UPCOMING" not in out

def test_cli_plan_json_with_limit(tmp_path, monkeypatch, capsys):
    import json
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.tracker import record_attempt

    cfg = Settings(data_dir=tmp_path / "data")
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(cfg.data_dir))
    for topic, score in [("OS", 40.0), ("CN", 50.0), ("DBMS", 55.0)]:
        record_attempt(topic, score, settings=cfg)

    rc = cli.main(["plan", "--threshold", "75", "--limit", "2", "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    parsed = json.loads(out)
    assert isinstance(parsed, list) and len(parsed) == 2

def test_cli_queue_json_with_limit(tmp_path, monkeypatch, capsys):
    import json
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.tracker import record_attempt

    cfg = Settings(data_dir=tmp_path / "data")
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(cfg.data_dir))
    for topic, score in [("OS", 40.0), ("CN", 50.0), ("DBMS", 55.0)]:
        record_attempt(topic, score, settings=cfg)

    rc = cli.main(["queue", "--limit", "2", "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    parsed = json.loads(out)
    assert isinstance(parsed, list) and len(parsed) <= 2
