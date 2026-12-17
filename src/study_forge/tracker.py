from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel, Field

from study_forge.config import Settings, get_settings


class TopicMasteryRecord(BaseModel):
    topic: str
    attempts: int = Field(default=0, ge=0)
    best_score: float = Field(default=0.0, ge=0.0, le=100.0)
    last_score: float = Field(default=0.0, ge=0.0, le=100.0)
    average_score: float = Field(default=0.0, ge=0.0, le=100.0)
    updated_at: str = ""


class RevisionRecommendation(BaseModel):
    topic: str
    priority: int = Field(ge=1)
    average_score: float = Field(ge=0.0, le=100.0)
    last_score: float = Field(ge=0.0, le=100.0)
    suggested_action: str


def _resolve_mastery_path(
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> Path:
    if mastery_path is not None:
        return mastery_path
    cfg = settings or get_settings()
    return cfg.mastery_path


def load_mastery(
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> dict[str, TopicMasteryRecord]:
    target = _resolve_mastery_path(mastery_path, settings)
    if not target.exists():
        return {}

    raw_text = target.read_text(encoding="utf-8").strip()
    if not raw_text:
        return {}

    payload = json.loads(raw_text)
    records: dict[str, TopicMasteryRecord] = {}
    for key, value in payload.items():
        clean_key = str(key).strip()
        if not clean_key or not isinstance(value, dict):
            continue
        records[clean_key] = TopicMasteryRecord(topic=clean_key, **value)
    return records


def record_attempt(
    topic: str,
    score_pct: float,
    *,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> dict[str, TopicMasteryRecord]:
    clean_topic = topic.strip()
    if not clean_topic:
        raise ValueError("Topic must not be empty.")

    clamped = max(0.0, min(100.0, float(score_pct)))
    records = load_mastery(mastery_path=mastery_path, settings=settings)

    existing = records.get(
        clean_topic,
        TopicMasteryRecord(topic=clean_topic),
    )
    prev_attempts = existing.attempts
    prev_avg = existing.average_score
    new_attempts = prev_attempts + 1
    new_avg = round(((prev_avg * prev_attempts) + clamped) / new_attempts, 1)

    updated = TopicMasteryRecord(
        topic=clean_topic,
        attempts=new_attempts,
        last_score=round(clamped, 1),
        best_score=round(max(existing.best_score, clamped), 1),
        average_score=new_avg,
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    records[clean_topic] = updated

    target = _resolve_mastery_path(mastery_path, settings)
    target.parent.mkdir(parents=True, exist_ok=True)
    serializable = {
        k: v.model_dump(exclude={"topic"})
        for k, v in records.items()
    }
    target.write_text(json.dumps(serializable, indent=2) + "\n", encoding="utf-8")
    return records


def get_weak_topics(
    threshold: float = 70.0,
    *,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> list[TopicMasteryRecord]:
    records = load_mastery(mastery_path=mastery_path, settings=settings)
    weak = [
        rec for rec in records.values()
        if rec.last_score < threshold or rec.average_score < threshold
    ]
    return sorted(weak, key=lambda item: item.average_score)


def build_revision_plan(
    threshold: float = 75.0,
    *,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> list[RevisionRecommendation]:
    weak = get_weak_topics(threshold=threshold, mastery_path=mastery_path, settings=settings)
    plan: list[RevisionRecommendation] = []
    for idx, rec in enumerate(weak, start=1):
        if rec.average_score < 50.0:
            action = "Re-read source notes, extract formulas/definitions, and drill flashcards before retrying."
        elif rec.last_score < rec.average_score:
            action = "Recent dip: review missed points and write one structured long-answer response."
        else:
            action = "Practice short and 10-mark exam questions to push mastery above target threshold."
        plan.append(
            RevisionRecommendation(
                topic=rec.topic,
                priority=idx,
                average_score=rec.average_score,
                last_score=rec.last_score,
                suggested_action=action,
            )
        )
    return plan

class MasterySummary(BaseModel):
    topic_count: int = Field(default=0, ge=0)
    total_attempts: int = Field(default=0, ge=0)
    overall_average: float = Field(default=0.0, ge=0.0, le=100.0)
    strongest_topic: str | None = None
    weakest_topic: str | None = None


def summarize_mastery(
    *,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> MasterySummary:
    records = list(load_mastery(mastery_path=mastery_path, settings=settings).values())
    if not records:
        return MasterySummary()
    total_attempts = sum(r.attempts for r in records)
    weighted_sum = sum(r.average_score * max(1, r.attempts) for r in records)
    denom = sum(max(1, r.attempts) for r in records)
    overall_avg = round(weighted_sum / denom, 1)
    by_avg = sorted(records, key=lambda r: (r.average_score, r.best_score))
    return MasterySummary(
        topic_count=len(records),
        total_attempts=total_attempts,
        overall_average=overall_avg,
        strongest_topic=by_avg[-1].topic,
        weakest_topic=by_avg[0].topic,
    )
