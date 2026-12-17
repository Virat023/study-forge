from pathlib import Path
from study_forge import cli
from study_forge.config import Settings
from study_forge.generator.questions import ExamQuestion, QuestionSet
from study_forge.tracker import record_attempt


def test_cli_generate_weak_topics_targets_lowest_scores(tmp_path: Path, monkeypatch):
    doc_file = tmp_path / "notes.md"
    doc_file.write_text("# OS\nDeadlocks and scheduling notes.", encoding="utf-8")

    cfg = Settings(data_dir=tmp_path)
    monkeypatch.setattr(cli, "get_settings", lambda: cfg)
    record_attempt("Deadlocks", 40.0, settings=cfg)
    record_attempt("CPU Scheduling", 55.0, settings=cfg)
    record_attempt("Paging", 92.0, settings=cfg)

    seen: dict[str, str] = {}

    def fake_questions(doc, *, topic, **kwargs):
        seen["topic"] = topic
        return QuestionSet(
            topic=topic,
            questions=[
                ExamQuestion(
                    question="State Coffman conditions.",
                    question_type="short",
                    marks=5,
                    model_answer="Mutual exclusion, hold and wait, no preemption, circular wait.",
                    source_ref="notes.md",
                )
            ],
        )

    monkeypatch.setattr(cli, "generate_exam_questions", fake_questions)
    rc = cli.main([
        "generate",
        str(doc_file),
        "--kind",
        "questions",
        "--topic",
        "Fallback",
        "--weak-topics",
        "--threshold",
        "75",
    ])
    assert rc == 0
    assert "Deadlocks" in seen["topic"]
    assert "CPU Scheduling" in seen["topic"]
    assert "Paging" not in seen["topic"]
