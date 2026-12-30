from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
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

class ReviewQueueItem(BaseModel):
    topic: str
    rank: int = Field(ge=1)
    urgency_score: float = Field(ge=0.0)
    average_score: float = Field(ge=0.0, le=100.0)
    last_score: float = Field(ge=0.0, le=100.0)
    attempts: int = Field(default=0, ge=0)
    days_since_review: float = Field(default=0.0, ge=0.0)
    recommended_interval_days: int = Field(default=1, ge=1)
    due_now: bool = True
    suggested_action: str


def _parse_iso_dt(value: str) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _interval_days(rec: TopicMasteryRecord) -> int:
    if rec.average_score < 50.0:
        return 1
    base = 1 if rec.attempts <= 1 else min(14, 2 ** min(rec.attempts - 1, 3))
    if rec.average_score >= 85.0:
        return min(21, base * 2)
    return base


def build_review_queue(
    threshold: float = 75.0,
    *,
    max_items: int = 10,
    now: datetime | None = None,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> list[ReviewQueueItem]:
    records = load_mastery(mastery_path=mastery_path, settings=settings)
    if not records or max_items <= 0:
        return []

    ref_now = (
        now.astimezone(timezone.utc)
        if (now is not None and now.tzinfo is not None)
        else ((now or datetime.now(timezone.utc)).replace(tzinfo=timezone.utc))
    )

    scored: list[tuple[float, ReviewQueueItem]] = []
    for rec in records.values():
        dt = _parse_iso_dt(rec.updated_at)
        elapsed_days = (
            max(0.0, (ref_now - dt).total_seconds() / 86400.0)
            if dt is not None
            else 7.0
        )
        interval = _interval_days(rec)
        overdue_ratio = elapsed_days / max(1, interval)
        due_now = (
            rec.average_score < threshold
            or rec.last_score < threshold
            or elapsed_days >= float(interval)
        )
        score_deficit = max(0.0, 100.0 - rec.average_score)
        dip_penalty = max(0.0, rec.average_score - rec.last_score) * 0.5
        urgency = round(score_deficit + dip_penalty + (overdue_ratio * 15.0), 2)

        if rec.average_score < 50.0:
            action = "Rebuild core concepts and run short active-recall drills today."
        elif elapsed_days >= float(interval):
            action = f"Spaced review due ({interval}d interval): re-test without notes."
        else:
            action = "Reinforce with mixed exam questions to raise mastery above target."

        scored.append(
            (
                urgency,
                ReviewQueueItem(
                    topic=rec.topic,
                    rank=1,
                    urgency_score=urgency,
                    average_score=rec.average_score,
                    last_score=rec.last_score,
                    attempts=rec.attempts,
                    days_since_review=round(elapsed_days, 1),
                    recommended_interval_days=interval,
                    due_now=due_now,
                    suggested_action=action,
                ),
            )
        )

    scored.sort(key=lambda pair: (-pair[0], pair[1].average_score, pair[1].topic))
    items: list[ReviewQueueItem] = []
    for idx, (_, item) in enumerate(scored[:max_items], start=1):
        items.append(item.model_copy(update={"rank": idx}))
    return items

def export_mastery_csv(
    *,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> str:
    """Export topic mastery records as a CSV string sorted weakest-first."""
    import csv
    import io

    records = sorted(
        load_mastery(mastery_path=mastery_path, settings=settings).values(),
        key=lambda r: (r.average_score, r.best_score, r.topic.lower()),
    )
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["topic", "attempts", "average_score", "best_score", "last_score", "updated_at"])
    for rec in records:
        writer.writerow([rec.topic, rec.attempts, rec.average_score, rec.best_score, rec.last_score, rec.updated_at])
    return buf.getvalue()


def export_mastery_json(
    *,
    mastery_path: Path | None = None,
    settings: Settings | None = None,
) -> str:
    """Export topic mastery records as a formatted JSON string sorted weakest-first."""
    records = sorted(
        load_mastery(mastery_path=mastery_path, settings=settings).values(),
        key=lambda r: (r.average_score, r.best_score, r.topic.lower()),
    )
    return json.dumps([rec.model_dump() for rec in records], indent=2)

def build_mastery_chart_rows(
    mastery: dict[str, dict] | None = None,
    *,
    weak_threshold: float = 60.0,
    strong_threshold: float = 80.0,
    settings: Settings | None = None,
) -> list[dict[str, object]]:
    """Return topic mastery rows sorted weakest-first for chart and table display."""
    data = mastery if mastery is not None else load_mastery(settings=settings)
    rows: list[dict[str, object]] = []
    for topic, stats in data.items():
        avg_score = round(float((stats.get("average_score", 0.0) if isinstance(stats, dict) else getattr(stats, "average_score", 0.0))), 1)
        best_score = round(float(stats.get("best_score", 0.0) if isinstance(stats, dict) else getattr(stats, "best_score", 0.0)), 1)
        attempts = int(stats.get("attempts", 0) if isinstance(stats, dict) else getattr(stats, "attempts", 0))
        if avg_score < weak_threshold:
            status = "Weak"
        elif avg_score < strong_threshold:
            status = "Developing"
        else:
            status = "Strong"
        rows.append(
            {
                "topic": topic,
                "average_score": avg_score,
                "best_score": best_score,
                "attempts": attempts,
                "status": status,
            }
        )
    rows.sort(key=lambda r: (float(r["average_score"]), str(r["topic"]).lower()))
    return rows

def compute_study_streak(
    mastery: dict[str, dict] | None = None,
    *,
    today: str | None = None,
    settings: Settings | None = None,
) -> dict[str, int]:
    """Compute current consecutive study-day streak and attempts recorded today."""
    from datetime import date, timedelta

    data = mastery if mastery is not None else load_mastery(settings=settings)
    ref_date = date.fromisoformat(today) if today else date.today()
    study_days: set[date] = set()
    attempts_today = 0

    for stats in data.values():
        last_seen = (
            (stats.get("last_reviewed") or stats.get("updated_at"))
            if isinstance(stats, dict)
            else (getattr(stats, "last_reviewed", None) or getattr(stats, "updated_at", None))
        ) or ""
        if isinstance(last_seen, str) and len(last_seen) >= 10:
            try:
                d = date.fromisoformat(last_seen[:10])
                study_days.add(d)
                if d == ref_date:
                    attempts_today += 1
            except ValueError:
                pass
        for entry in (stats.get("history", []) if isinstance(stats, dict) else getattr(stats, "history", [])) or []:
            ts = entry.get("timestamp", "") if isinstance(entry, dict) else ""
            if isinstance(ts, str) and len(ts) >= 10:
                try:
                    d = date.fromisoformat(ts[:10])
                    study_days.add(d)
                    if d == ref_date:
                        attempts_today += 1
                except ValueError:
                    pass

    streak = 0
    cursor = ref_date
    while cursor in study_days:
        streak += 1
        cursor -= timedelta(days=1)

    return {"current_streak": streak, "attempts_today": attempts_today}

def compute_daily_goal_progress(
    attempts_today: int,
    *,
    target: int = 5,
) -> dict[str, object]:
    """Compute daily study-goal completion ratio, remaining count, and goal_met flag."""
    safe_attempts = max(0, int(attempts_today))
    safe_target = max(1, int(target))
    ratio = min(1.0, safe_attempts / safe_target)
    remaining = max(0, safe_target - safe_attempts)
    return {
        "attempts_today": safe_attempts,
        "target": safe_target,
        "ratio": round(ratio, 3),
        "remaining": remaining,
        "goal_met": safe_attempts >= safe_target,
    }
