from study_forge.generator.questions import (
    ExamQuestion,
    QuestionSet,
    format_answer_key_md,
    format_question_paper_md,
)
from study_forge.generator.summaries import format_formula_sheet_md


def test_question_paper_and_answer_key_formatting():
    qset = QuestionSet(
        topic="Operating Systems",
        questions=[
            ExamQuestion(
                question_type="short",
                marks=5,
                question="Define deadlock and list the four Coffman conditions.",
                model_answer="Mutual exclusion, hold and wait, no preemption, circular wait.",
                source_ref="Page 12",
            )
        ],
    )
    paper = format_question_paper_md(qset)
    assert "# Question Paper: Operating Systems" in paper
    assert "Define deadlock" in paper
    assert "Mutual exclusion" not in paper

    key = format_answer_key_md(qset)
    assert "# Answer Key: Operating Systems" in key
    assert "**Model Answer:** Mutual exclusion" in key


def test_formula_sheet_formatting():
    sheet = format_formula_sheet_md("Computer Networks", "- Throughput = Window Size / RTT")
    assert sheet.startswith("# Formula Sheet: Computer Networks")
    assert "Throughput = Window Size / RTT" in sheet
