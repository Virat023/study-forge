from __future__ import annotations

SELF_RATINGS: dict[str, float] = {
    "Needs Work": 40.0,
    "Getting There": 70.0,
    "Confident": 95.0,
}


def clamp_index(index: int, total: int) -> int:
    if total <= 0:
        return 0
    return max(0, min(index, total - 1))


def step_index(current: int, delta: int, total: int) -> int:
    if total <= 0:
        return 0
    return clamp_index(current + delta, total)


def rating_to_score(label: str) -> float:
    key = label.strip()
    if key not in SELF_RATINGS:
        raise ValueError(f"Unknown self-rating label: {label!r}")
    return SELF_RATINGS[key]

from dataclasses import dataclass


@dataclass(frozen=True)
class ExamRollup:
    question_count: int
    awarded_marks: float
    max_marks: float
    percentage: float


def summarize_exam_scores(items: list[tuple[float, float]]) -> ExamRollup:
    """Roll up (awarded_marks, max_marks) pairs into an overall mock-exam summary."""
    if not items:
        return ExamRollup(question_count=0, awarded_marks=0.0, max_marks=0.0, percentage=0.0)

    total_max = 0.0
    total_awarded = 0.0
    for awarded, max_m in items:
        safe_max = max(0.0, float(max_m))
        safe_awarded = max(0.0, min(float(awarded), safe_max)) if safe_max > 0 else 0.0
        total_max += safe_max
        total_awarded += safe_awarded

    pct = round((total_awarded / total_max) * 100.0, 2) if total_max > 0 else 0.0
    return ExamRollup(
        question_count=len(items),
        awarded_marks=round(total_awarded, 2),
        max_marks=round(total_max, 2),
        percentage=pct,
    )

@dataclass(frozen=True)
class ExamTimerSnapshot:
    elapsed_seconds: int
    remaining_seconds: int
    elapsed_minutes: int
    is_overtime: bool


def compute_exam_timer(
    *,
    duration_minutes: int,
    elapsed_before_seconds: float = 0.0,
    running_since_epoch: float | None = None,
    now_epoch: float = 0.0,
) -> ExamTimerSnapshot:
    """Compute elapsed/remaining exam time without relying on wall-clock side effects."""
    safe_duration_sec = max(0, int(duration_minutes)) * 60
    active_delta = max(0.0, float(now_epoch) - float(running_since_epoch)) if running_since_epoch is not None else 0.0
    total_elapsed = max(0, int(max(0.0, float(elapsed_before_seconds)) + active_delta))
    remaining = safe_duration_sec - total_elapsed
    return ExamTimerSnapshot(
        elapsed_seconds=total_elapsed,
        remaining_seconds=remaining,
        elapsed_minutes=total_elapsed // 60,
        is_overtime=remaining < 0,
    )

@dataclass(frozen=True)
class FlashcardDeckState:
    index: int
    total: int
    revealed: bool
    again_count: int
    good_count: int
    easy_count: int


def advance_flashcard_deck(
    *,
    total: int,
    index: int = 0,
    revealed: bool = False,
    again_count: int = 0,
    good_count: int = 0,
    easy_count: int = 0,
    action: str,
) -> FlashcardDeckState:
    """Pure state transition for interactive flashcard study decks."""
    safe_total = max(0, int(total))
    if safe_total == 0:
        return FlashcardDeckState(
            index=0,
            total=0,
            revealed=False,
            again_count=max(0, int(again_count)),
            good_count=max(0, int(good_count)),
            easy_count=max(0, int(easy_count)),
        )

    idx = max(0, min(int(index), safe_total - 1))
    again = max(0, int(again_count))
    good = max(0, int(good_count))
    easy = max(0, int(easy_count))
    rev = bool(revealed)

    if action == "reveal":
        rev = True
    elif action == "again":
        again += 1
        idx = (idx + 1) % safe_total
        rev = False
    elif action == "good":
        good += 1
        idx = (idx + 1) % safe_total
        rev = False
    elif action == "easy":
        easy += 1
        idx = (idx + 1) % safe_total
        rev = False
    elif action == "reset":
        idx = 0
        rev = False
        again = 0
        good = 0
        easy = 0
    else:
        raise ValueError(f"Unsupported flashcard action: {action}")

    return FlashcardDeckState(
        index=idx,
        total=safe_total,
        revealed=rev,
        again_count=again,
        good_count=good,
        easy_count=easy,
    )

def compute_deck_score(
    *,
    again_count: int = 0,
    good_count: int = 0,
    easy_count: int = 0,
) -> float:
    """Convert flashcard ratings into a 0-100 mastery score."""
    again = max(0, int(again_count))
    good = max(0, int(good_count))
    easy = max(0, int(easy_count))
    total = again + good + easy
    if total == 0:
        return 0.0
    weighted = (again * 25.0) + (good * 75.0) + (easy * 100.0)
    return round(weighted / total, 1)
