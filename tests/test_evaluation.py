from pathlib import Path
import pytest

from study_forge.config import Settings
from study_forge.evaluation import answer_evaluator
from study_forge.ingestion.document_loader import DocumentChunk, LoadedDocument


def _sample_doc() -> LoadedDocument:
    return LoadedDocument(
        source_path=Path("os_unit2.md"),
        source_name="os_unit2.md",
        file_type="md",
        chunks=[
            DocumentChunk(
                chunk_id=1,
                source_name="os_unit2.md",
                file_type="md",
                section_title="Paging",
                text="Page size is 4 KB. TLB caches recent page-to-frame translations.",
            )
        ],
    )


def test_evaluate_answer_parses_json_and_computes_marks(monkeypatch):
    monkeypatch.setattr(
        answer_evaluator,
        "generate_text",
        lambda *a, **kw: (
            '{"score_pct": 75, "verdict": "Strong", '
            '"missing_points": ["TLB hit ratio impact"], '
            '"corrections": "State 4 KB page size explicitly.", '
            '"improved_answer": "TLB speeds up address translation by caching page table entries."}'
        ),
    )

    ev = answer_evaluator.evaluate_answer(
        question="How does a TLB improve paging performance?",
        student_answer="It caches translations.",
        topic="Virtual Memory",
        max_marks=10,
        document=_sample_doc(),
        settings=Settings(),
    )

    assert ev.score_pct == 75.0
    assert ev.awarded_marks == 7.5
    assert ev.max_marks == 10.0
    assert ev.verdict == "Strong"
    assert ev.missing_points == ["TLB hit ratio impact"]


def test_evaluate_answer_falls_back_on_malformed_json(monkeypatch):
    monkeypatch.setattr(
        answer_evaluator,
        "generate_text",
        lambda *a, **kw: "Partial answer; mention page table walk.",
    )

    ev = answer_evaluator.evaluate_answer(
        question="What happens on a TLB miss?",
        student_answer="A page table lookup happens.",
        topic="Virtual Memory",
        max_marks=5,
        model_answer="Access page table in main memory and update TLB.",
        settings=Settings(),
    )

    assert ev.score_pct == 50.0
    assert ev.awarded_marks == 2.5
    assert "page table walk" in ev.corrections


def test_evaluate_answer_rejects_empty_question_or_answer():
    with pytest.raises(ValueError):
        answer_evaluator.evaluate_answer("", "Some answer")

    with pytest.raises(ValueError):
        answer_evaluator.evaluate_answer("Some question", "   ")
