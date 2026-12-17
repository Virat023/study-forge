from __future__ import annotations

from pydantic import BaseModel, Field

from study_forge.config import Settings, get_settings
from study_forge.generator.llm import generate_text
from study_forge.ingestion.document_loader import LoadedDocument


GROUNDING_SYSTEM_PROMPT = (
    "You are StudyForge, an exam-focused study assistant. "
    "Ground every explanation, definition, and formula strictly in the provided source material. "
    "Cite page numbers or section titles when available. "
    "Never invent facts or formulas outside the source material. "
    "If requested details are missing from the source material, state explicitly: "
    "'Not found in the provided source material.'"
)


class SummaryRequest(BaseModel):
    topic: str = Field(min_length=1)
    max_chars: int = Field(default=14000, ge=500, le=120000)


def _format_source_context(document: LoadedDocument, max_chars: int) -> str:
    parts: list[str] = []
    used = 0
    for chunk in document.chunks:
        loc = f"Page {chunk.page_number}" if chunk.page_number is not None else chunk.section_title
        block = f"\n{chunk.text}"
        if used + len(block) > max_chars and parts:
            break
        parts.append(block)
        used += len(block) + 2
    return "\n\n".join(parts)


def generate_concept_summary(
    document: LoadedDocument,
    topic: str = "Core Concepts",
    *,
    model: str | None = None,
    temperature: float | None = None,
    settings: Settings | None = None,
    max_chars: int = 14000,
) -> str:
    clean_topic = topic.strip() or "Core Concepts"
    cfg = settings or get_settings()
    context = _format_source_context(document, max_chars=max_chars)

    prompt = (
        f"Topic focus: {clean_topic}\n"
        "Task: Create a clear, exam-oriented concept summary from the source material below.\n"
        "Include:\n"
        "- Simplified explanations of core concepts and key terms\n"
        "- Structured exam-ready points (suitable for short and 10/15-mark answers) where supported\n"
        "- Source references (page number or section title) for each point\n"
        "- Explicit notice ('Not found in the provided source material.') for any aspect of the topic absent from the text\n\n"
        f"Source Material:\n{context}"
    )

    return generate_text(
        prompt,
        system_prompt=GROUNDING_SYSTEM_PROMPT,
        model=model,
        temperature=temperature,
        settings=cfg,
    )


def extract_formulas(
    document: LoadedDocument,
    topic: str = "Formulas & Equations",
    *,
    model: str | None = None,
    temperature: float | None = None,
    settings: Settings | None = None,
    max_chars: int = 14000,
) -> str:
    clean_topic = topic.strip() or "Formulas & Equations"
    cfg = settings or get_settings()
    context = _format_source_context(document, max_chars=max_chars)

    prompt = (
        f"Topic focus: {clean_topic}\n"
        "Task: Extract all formulas, equations, rules, and quantitative relationships present in the source material.\n"
        "For each item found, show:\n"
        "- Formula or mathematical/rule expression\n"
        "- Meaning of each symbol or variable (only if stated in the source)\n"
        "- Source location (page number or section title)\n"
        "If no formulas or equations exist in the source material, state clearly: "
        "'Not found in the provided source material.'\n\n"
        f"Source Material:\n{context}"
    )

    return generate_text(
        prompt,
        system_prompt=GROUNDING_SYSTEM_PROMPT,
        model=model,
        temperature=temperature,
        settings=cfg,
    )

def format_formula_sheet_md(topic: str, formulas_text: str) -> str:
    clean_topic = topic.strip() or "Formulas & Equations"
    content = formulas_text.strip()
    return f"# Formula Sheet: {clean_topic}\n\n{content}\n".strip()
