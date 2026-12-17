from __future__ import annotations

import json
import re
from typing import Literal
from pydantic import BaseModel, Field

from study_forge.config import Settings, get_settings
from study_forge.generator.llm import generate_text
from study_forge.generator.summaries import GROUNDING_SYSTEM_PROMPT, _format_source_context
from study_forge.ingestion.document_loader import LoadedDocument


class ExamQuestion(BaseModel):
    question_type: Literal["short", "long"] = "short"
    marks: int = Field(default=5, ge=1, le=25)
    question: str = Field(min_length=1)
    model_answer: str = Field(min_length=1)
    source_ref: str = "Source Material"


class QuestionSet(BaseModel):
    topic: str
    questions: list[ExamQuestion] = Field(default_factory=list)


def _extract_json_array(raw: str) -> list[dict]:
    cleaned = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    candidate = fenced.group(1) if fenced else cleaned
    if not candidate.lstrip().startswith("["):
        start = candidate.find("[")
        end = candidate.rfind("]")
        if start != -1 and end != -1 and end > start:
            candidate = candidate[start : end + 1]
    parsed = json.loads(candidate)
    if not isinstance(parsed, list):
        raise ValueError("Expected a JSON array of exam questions.")
    return [item for item in parsed if isinstance(item, dict)]


def generate_exam_questions(
    document: LoadedDocument,
    topic: str = "Exam Practice",
    *,
    short_count: int = 3,
    long_count: int = 2,
    model: str | None = None,
    temperature: float | None = None,
    settings: Settings | None = None,
    max_chars: int = 14000,
) -> QuestionSet:
    clean_topic = topic.strip() or "Exam Practice"
    s_count = max(0, min(15, int(short_count)))
    l_count = max(0, min(10, int(long_count)))
    total_requested = max(1, s_count + l_count)
    cfg = settings or get_settings()
    context = _format_source_context(document, max_chars=max_chars)

    prompt = (
        f"Topic focus: {clean_topic}\n"
        f"Task: Create {s_count} short-answer questions and {l_count} long-answer (10/15-mark style) "
        "exam questions strictly from the source material.\n"
        "Return ONLY a valid JSON array of objects, each with keys:\n"
        '  - "question_type": "short" or "long"\n'
        '  - "marks": integer marks weight (e.g., 2 or 5 for short; 10 or 15 for long)\n'
        '  - "question": exam question text\n'
        '  - "model_answer": structured answer grounded strictly in the source material\n'
        '  - "source_ref": page number or section title from the text\n\n'
        f"Source Material:\n{context}"
    )

    raw_reply = generate_text(
        prompt,
        system_prompt=GROUNDING_SYSTEM_PROMPT,
        model=model,
        temperature=temperature,
        settings=cfg,
    )

    questions: list[ExamQuestion] = []
    try:
        items = _extract_json_array(raw_reply)
        for item in items:
            q_type_raw = str(item.get("question_type", "short")).strip().lower()
            q_type: Literal["short", "long"] = "long" if q_type_raw == "long" else "short"
            default_marks = 10 if q_type == "long" else 5
            marks_val = item.get("marks", default_marks)
            try:
                marks = max(1, min(25, int(marks_val)))
            except (TypeError, ValueError):
                marks = default_marks

            question_text = str(item.get("question", "")).strip()
            answer_text = str(item.get("model_answer", "")).strip()
            source_ref = str(item.get("source_ref", "")).strip() or "Source Material"
            if question_text and answer_text:
                questions.append(
                    ExamQuestion(
                        question_type=q_type,
                        marks=marks,
                        question=question_text,
                        model_answer=answer_text,
                        source_ref=source_ref,
                    )
                )
    except Exception:
        pass

    if not questions:
        questions.append(
            ExamQuestion(
                question_type="long",
                marks=10,
                question=f"Explain key exam concepts for {clean_topic} based on the provided material.",
                model_answer=raw_reply,
                source_ref=document.source_name,
            )
        )

    return QuestionSet(topic=clean_topic, questions=questions[:total_requested])

def format_question_paper_md(qset: QuestionSet) -> str:
    lines = [f"# Question Paper: {qset.topic}", ""]
    total_marks = sum(q.marks for q in qset.questions)
    lines.append(f"**Total Questions:** {len(qset.questions)} | **Total Marks:** {total_marks}")
    lines.append("")
    for idx, q in enumerate(qset.questions, start=1):
        lines.append(f"### Q{idx} ({q.question_type.upper()} | {q.marks} Marks | *{q.source_ref}*)")
        lines.append(q.question)
        lines.append("")
    return "\n".join(lines).strip()


def format_answer_key_md(qset: QuestionSet) -> str:
    lines = [f"# Answer Key: {qset.topic}", ""]
    for idx, q in enumerate(qset.questions, start=1):
        lines.append(f"### Q{idx} ({q.question_type.upper()} | {q.marks} Marks | *{q.source_ref}*)")
        lines.append(f"**Question:** {q.question}")
        lines.append("")
        lines.append(f"**Model Answer:** {q.model_answer}")
        lines.append("")
    return "\n".join(lines).strip()
