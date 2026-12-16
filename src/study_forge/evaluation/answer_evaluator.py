from __future__ import annotations

import json
import re
from pydantic import BaseModel, Field

from study_forge.config import Settings, get_settings
from study_forge.generator.llm import generate_text
from study_forge.generator.summaries import GROUNDING_SYSTEM_PROMPT, _format_source_context
from study_forge.ingestion.document_loader import LoadedDocument


class AnswerEvaluation(BaseModel):
    topic: str
    question: str
    score_pct: float = Field(ge=0.0, le=100.0)
    awarded_marks: float = Field(ge=0.0)
    max_marks: float = Field(gt=0.0)
    verdict: str = "Needs Improvement"
    missing_points: list[str] = Field(default_factory=list)
    corrections: str = ""
    improved_answer: str = ""


def _extract_json_object(raw: str) -> dict:
    cleaned = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    candidate = fenced.group(1) if fenced else cleaned
    if not candidate.lstrip().startswith("{"):
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = candidate[start : end + 1]
    parsed = json.loads(candidate)
    if not isinstance(parsed, dict):
        raise ValueError("Expected a JSON object for answer evaluation.")
    return parsed


def evaluate_answer(
    question: str,
    student_answer: str,
    *,
    topic: str = "General Revision",
    max_marks: float = 10.0,
    model_answer: str = "",
    document: LoadedDocument | None = None,
    model: str | None = None,
    temperature: float | None = None,
    settings: Settings | None = None,
    max_chars: int = 12000,
) -> AnswerEvaluation:
    clean_question = question.strip()
    clean_answer = student_answer.strip()
    clean_topic = topic.strip() or "General Revision"
    marks_cap = max(1.0, float(max_marks))

    if not clean_question:
        raise ValueError("Question must not be empty.")
    if not clean_answer:
        raise ValueError("Student answer must not be empty.")

    cfg = settings or get_settings()
    source_block = (
        _format_source_context(document, max_chars=max_chars)
        if document is not None
        else "No source document attached; evaluate against the model answer and exam accuracy."
    )
    ref_block = f"\nReference / Model Answer:\n{model_answer.strip()}" if model_answer.strip() else ""

    prompt = (
        f"Topic: {clean_topic}\n"
        f"Question ({marks_cap:g} marks): {clean_question}\n"
        f"Student Answer: {clean_answer}\n"
        f"{ref_block}\n\n"
        f"Source Material:\n{source_block}\n\n"
        "Evaluate the student answer strictly against the source material and reference answer.\n"
        "Return ONLY a valid JSON object with keys:\n"
        '  - "score_pct": number between 0 and 100\n'
        '  - "verdict": short label ("Strong", "Partial", or "Needs Improvement")\n'
        '  - "missing_points": list of concise strings noting omitted key points or unsupported claims\n'
        '  - "corrections": concise factual/conceptual corrections grounded in the source\n'
        '  - "improved_answer": clear exam-ready answer grounded in the source material'
    )

    raw_reply = generate_text(
        prompt,
        system_prompt=GROUNDING_SYSTEM_PROMPT,
        model=model,
        temperature=temperature,
        settings=cfg,
    )

    try:
        data = _extract_json_object(raw_reply)
        score_pct = max(0.0, min(100.0, float(data.get("score_pct", 0.0))))
        verdict = str(data.get("verdict", "Partial")).strip() or "Partial"
        raw_missing = data.get("missing_points", [])
        missing_points = (
            [str(item).strip() for item in raw_missing if str(item).strip()]
            if isinstance(raw_missing, list)
            else []
        )
        corrections = str(data.get("corrections", "")).strip()
        improved_answer = str(data.get("improved_answer", "")).strip()
    except Exception:
        score_pct = 50.0
        verdict = "Partial"
        missing_points = []
        corrections = raw_reply
        improved_answer = model_answer.strip() or raw_reply

    awarded = round((score_pct / 100.0) * marks_cap, 2)
    return AnswerEvaluation(
        topic=clean_topic,
        question=clean_question,
        score_pct=round(score_pct, 1),
        awarded_marks=awarded,
        max_marks=marks_cap,
        verdict=verdict,
        missing_points=missing_points,
        corrections=corrections,
        improved_answer=improved_answer,
    )
