from pathlib import Path
from study_forge import cli
from study_forge.config import Settings
from study_forge.generator.questions import ExamQuestion, QuestionSet
from study_forge.sessions import StudySession, save_session


def test_cli_sessions_list_show_and_delete(tmp_path, monkeypatch, capsys):
    settings = Settings(data_dir=tmp_path)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)

    sess = StudySession(
        session_id="os_deadlocks_01",
        topic="Operating Systems",
        kind="questions",
        tags=["deadlock"],
        markdown_output="# Sample Session",
    )
    save_session(sess, settings=settings)

    assert cli.main(["sessions", "--list"]) == 0
    out = capsys.readouterr().out
    assert "os_deadlocks_01" in out

    assert cli.main(["sessions", "--show", "os_deadlocks_01"]) == 0
    out = capsys.readouterr().out
    assert "# Sample Session" in out

    assert cli.main(["sessions", "--delete", "os_deadlocks_01"]) == 0
    assert cli.main(["sessions", "--show", "os_deadlocks_01"]) == 1


def test_cli_generate_question_paper_and_answer_key_files(tmp_path, monkeypatch):
    doc_file = tmp_path / "notes.md"
    doc_file.write_text("# Deadlocks\nCoffman conditions govern deadlocks.", encoding="utf-8")

    qp_path = tmp_path / "out" / "paper.md"
    ak_path = tmp_path / "out" / "key.md"

    def fake_questions(*args, **kwargs):
        return QuestionSet(
            topic="Deadlocks",
            questions=[
                ExamQuestion(
                    question_type="short",
                    marks=5,
                    question="What are Coffman conditions?",
                    model_answer="SECRET_MODEL_ANSWER",
                    source_ref="Deadlocks",
                )
            ],
        )

    monkeypatch.setattr(cli, "generate_exam_questions", fake_questions)

    rc = cli.main(
        [
            "generate",
            str(doc_file),
            "--kind",
            "questions",
            "--topic",
            "Deadlocks",
            "--question-paper",
            str(qp_path),
            "--answer-key",
            str(ak_path),
        ]
    )
    assert rc == 0
    assert qp_path.exists() and ak_path.exists()
    paper_txt = qp_path.read_text(encoding="utf-8")
    key_txt = ak_path.read_text(encoding="utf-8")
    assert "What are Coffman conditions?" in paper_txt
    assert "SECRET_MODEL_ANSWER" not in paper_txt
    assert "SECRET_MODEL_ANSWER" in key_txt


def test_cli_sessions_tag_filter_and_export_all(tmp_path: Path, monkeypatch, capsys):
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.sessions import StudySession, save_session

    cfg = Settings(data_dir=tmp_path)
    monkeypatch.setattr(cli, "get_settings", lambda: cfg)

    save_session(
        StudySession(
            session_id="s-os-1",
            topic="Deadlocks",
            kind="summary",
            tags=["os", "midterm"],
            markdown_output="# Deadlocks\nCoffman conditions.",
        ),
        settings=cfg,
    )
    save_session(
        StudySession(
            session_id="s-db-1",
            topic="BCNF",
            kind="flashcards",
            tags=["dbms"],
            markdown_output="# BCNF\nNormal form.",
        ),
        settings=cfg,
    )

    rc = cli.main(["sessions", "--list", "--tag", "OS"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "s-os-1" in out
    assert "s-db-1" not in out

    export_dir = tmp_path / "exports"
    rc_exp = cli.main(["sessions", "--export-all", str(export_dir), "--tag", "midterm"])
    assert rc_exp == 0
    exported_file = export_dir / "s-os-1_bundle.md"
    assert exported_file.exists()
    assert "Coffman conditions." in exported_file.read_text(encoding="utf-8")
    assert not (export_dir / "s-db-1_bundle.md").exists()
