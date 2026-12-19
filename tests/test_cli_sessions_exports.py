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


def test_cli_sessions_zip_export_and_import(tmp_path: Path, monkeypatch, capsys):
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.sessions import StudySession, load_session, save_session

    src_cfg = Settings(data_dir=tmp_path / "src_data")
    dst_cfg = Settings(data_dir=tmp_path / "dst_data")
    monkeypatch.setattr(cli, "get_settings", lambda: src_cfg)

    save_session(
        StudySession(
            session_id="s-net-1",
            topic="TCP Congestion",
            kind="summary",
            tags=["cn"],
            markdown_output="# TCP Congestion\nAIMD window.",
        ),
        settings=src_cfg,
    )

    archive = tmp_path / "sessions_backup.zip"
    assert cli.main(["sessions", "--export-zip", str(archive)]) == 0
    assert archive.exists()

    monkeypatch.setattr(cli, "get_settings", lambda: dst_cfg)
    save_session(
        StudySession(
            session_id="s-net-1",
            topic="Old Topic",
            kind="summary",
            tags=["cn"],
            markdown_output="# Old",
        ),
        settings=dst_cfg,
    )

    # Skips existing without --overwrite
    assert cli.main(["sessions", "--import-zip", str(archive)]) == 0
    assert "Imported 0 session(s)" in capsys.readouterr().out
    assert load_session("s-net-1", settings=dst_cfg).topic == "Old Topic"

    # Restores with --overwrite
    assert cli.main(["sessions", "--import-zip", str(archive), "--overwrite"]) == 0
    assert "Imported 1 session(s)" in capsys.readouterr().out
    assert load_session("s-net-1", settings=dst_cfg).topic == "TCP Congestion"

def test_cli_sessions_merge_workflows(tmp_path: Path, monkeypatch, capsys):
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.sessions import StudySession, load_session, save_session

    data_dir = tmp_path / "data"
    cfg = Settings(data_dir=data_dir)
    save_session(
        StudySession(
            session_id="s-net-1",
            topic="TCP Congestion",
            kind="summary",
            tags=["cn", "tcp"],
            markdown_output="AIMD and slow start.",
        ),
        settings=cfg,
    )
    save_session(
        StudySession(
            session_id="s-net-2",
            topic="DNS Resolution",
            kind="summary",
            tags=["tcp", "dns"],
            markdown_output="Recursive vs iterative queries.",
        ),
        settings=cfg,
    )
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    # Happy path merge
    rc = cli.main(
        [
            "sessions",
            "--merge",
            "s-net-1,s-net-2",
            "--title",
            "Networks Revision Pack",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "Merged 2 sessions" in out
    merged = load_session("merged-s-net-1-s-net-2", settings=cfg)
    assert merged.topic == "Networks Revision Pack"
    assert merged.tags == ["cn", "tcp", "dns"]

    # Fewer than two session IDs
    rc_short = cli.main(["sessions", "--merge", "s-net-1", "--title", "Too Short"])
    err_short = capsys.readouterr().err
    assert rc_short == 1
    assert "At least two session IDs" in err_short

    # Missing session ID
    rc_missing = cli.main(["sessions", "--merge", "s-net-1,does-not-exist", "--title", "Missing"])
    err_missing = capsys.readouterr().err
    assert rc_missing == 1
    assert "Error:" in err_missing

def test_cli_sessions_merge_pdf_export(tmp_path: Path, monkeypatch, capsys):
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.sessions import StudySession, save_session

    data_dir = tmp_path / "data"
    cfg = Settings(data_dir=data_dir)
    save_session(StudySession(session_id="p1", topic="Pipelining", kind="summary", tags=["coa"], markdown_output="Stage latency."), settings=cfg)
    save_session(StudySession(session_id="p2", topic="Caches", kind="summary", tags=["coa"], markdown_output="LRU hit rate."), settings=cfg)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(data_dir))

    out_pdf = tmp_path / "exports" / "coa_pack.pdf"
    rc = cli.main(["sessions", "--merge", "p1,p2", "--title", "COA Pack", "--pdf", str(out_pdf)])
    out = capsys.readouterr().out
    assert rc == 0
    assert out_pdf.exists() and out_pdf.stat().st_size > 0
    assert str(out_pdf) in out or "coa_pack.pdf" in out

def test_cli_sessions_list_kind_filter(tmp_path: Path, monkeypatch, capsys):
    from study_forge import cli
    from study_forge.config import Settings
    from study_forge.sessions import StudySession, save_session

    cfg = Settings(data_dir=tmp_path / "data")
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(cfg.data_dir))
    save_session(StudySession(session_id="k1", topic="TCP", kind="summary", markdown_output="Notes"), settings=cfg)
    save_session(StudySession(session_id="k2", topic="CN Pack", kind="merged", markdown_output="Combined"), settings=cfg)

    rc = cli.main(["sessions", "--list", "--kind", "merged"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "k2" in out

def test_cli_sessions_json_output(tmp_path, monkeypatch, capsys):
    import json
    from study_forge import cli
    from study_forge.config import Settings

    cfg = Settings(data_dir=tmp_path / "data")
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STUDY_FORGE_DATA_DIR", str(cfg.data_dir))

    rc = cli.main(["sessions", "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    parsed = json.loads(out)
    assert isinstance(parsed, list)
