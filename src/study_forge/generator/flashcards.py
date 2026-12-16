from __future__ import annotations

import json
import re
from pydantic import BaseModel, Field

from study_forge.config import Settings, get_settings
from study_forge.generator.llm import generate_text
from study_forge.generator.summaries import GROUNDING_SYSTEM_PROMPT, _format_source_context
from study_forge.ingestion.document_loader import LoadedDocument


class Flashcard(BaseModel):
    front: str = Field(min_length=1)
    back: str = Field(min_length=1)
    source_ref: str = "Source Material"


class FlashcardDeck(BaseModel):
    topic: str
    cards: list[Flashcard] = Field(default_factory=list)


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
        raise ValueError("Expected a JSON array of flashcards.")
    return [item for item in parsed if isinstance(item, dict)]


def generate_flashcards(
    document: LoadedDocument,
    topic: str = "Active Recall",
    *,
    count: int = 6,
    model: str | None = None,
    temperature: float | None = None,
    settings: Settings | None = None,
    max_chars: int = 14000,
) -> FlashcardDeck:
    clean_topic = topic.strip() or "Active Recall"
    card_count = max(1, min(20, int(count)))
    cfg = settings or get_settings()
    context = _format_source_context(document, max_chars=max_chars)

    prompt = (
        f"Topic focus: {clean_topic}\n"
        f"Task: Create {card_count} concise active-recall flashcards strictly from the source material.\n"
        "Return ONLY a valid JSON array of objects, each with keys:\n"
        '  - "front": clear exam-style question or prompt\n'
        '  - "back": concise answer grounded in the text (or "Not found in the provided source material.")\n'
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

    cards: list[Flashcard] = []
    try:
        items = _extract_json_array(raw_reply)
        for item in items:
            front = str(item.get("front", "")).strip()
            back = str(item.get("back", "")).strip()
            source_ref = str(item.get("source_ref", "")).strip() or "Source Material"
            if front and back:
                cards.append(Flashcard(front=front, back=back, source_ref=source_ref))
    except Exception:
        pass

    if not cards:
        cards.append(
            Flashcard(
                front=f"Key concepts for {clean_topic}",
                back=raw_reply,
                source_ref=document.source_name,
            )
        )

    return FlashcardDeck(topic=clean_topic, cards=cards[:card_count])

def _sanitize_anki_field(value: str) -> str:
    # Replace tabs and normalize newlines so Anki tab-delimited imports stay one note per row
    collapsed = " ".join(part.strip() for part in value.replace("\t", " ").splitlines() if part.strip())
    return collapsed


def format_flashcards_csv(deck: FlashcardDeck) -> str:
    import csv
    import io

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["front", "back", "topic", "source_ref"])
    for card in deck.cards:
        writer.writerow([card.front, card.back, deck.topic, card.source_ref])
    return buf.getvalue().strip()


def format_flashcards_anki(deck: FlashcardDeck, *, include_headers: bool = True) -> str:
    lines: list[str] = []
    if include_headers:
        lines.append("#separator:tab")
        lines.append("#html:false")
    for card in deck.cards:
        front = _sanitize_anki_field(card.front)
        back = _sanitize_anki_field(card.back)
        tag = _sanitize_anki_field(f"{deck.topic} :: {card.source_ref}")
        lines.append(f"{front}\t{back}\t{tag}")
    return "\n".join(lines).strip()
