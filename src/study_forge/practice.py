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
