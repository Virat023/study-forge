import pytest

from study_forge.practice import clamp_index, rating_to_score, step_index


def test_index_navigation_bounds():
    assert clamp_index(-2, 5) == 0
    assert clamp_index(9, 5) == 4
    assert clamp_index(2, 0) == 0
    assert step_index(0, -1, 4) == 0
    assert step_index(3, 1, 4) == 3
    assert step_index(1, 1, 4) == 2


def test_rating_to_score_valid_and_invalid():
    assert rating_to_score("Needs Work") == 40.0
    assert rating_to_score("Getting There") == 70.0
    assert rating_to_score("Confident") == 95.0
    with pytest.raises(ValueError):
        rating_to_score("Unknown")

def test_summarize_exam_scores():
    from study_forge.practice import ExamRollup, summarize_exam_scores

    empty = summarize_exam_scores([])
    assert empty == ExamRollup(question_count=0, awarded_marks=0.0, max_marks=0.0, percentage=0.0)

    summary = summarize_exam_scores([(8.0, 10.0), (4.5, 5.0), (12.0, 10.0)])
    assert summary.question_count == 3
    assert summary.awarded_marks == 22.5
    assert summary.max_marks == 25.0
    assert summary.percentage == 90.0

def test_compute_exam_timer():
    from study_forge.practice import compute_exam_timer

    paused = compute_exam_timer(duration_minutes=30, elapsed_before_seconds=125.0)
    assert paused.elapsed_seconds == 125
    assert paused.remaining_seconds == 1675
    assert paused.elapsed_minutes == 2
    assert paused.is_overtime is False

    running = compute_exam_timer(
        duration_minutes=1,
        elapsed_before_seconds=30.0,
        running_since_epoch=1000.0,
        now_epoch=1045.0,
    )
    assert running.elapsed_seconds == 75
    assert running.remaining_seconds == -15
    assert running.elapsed_minutes == 1
    assert running.is_overtime is True

def test_advance_flashcard_deck():
    from study_forge.practice import advance_flashcard_deck

    s0 = advance_flashcard_deck(total=2, action="reveal")
    assert s0.revealed is True
    assert s0.index == 0

    s1 = advance_flashcard_deck(total=2, index=s0.index, revealed=s0.revealed, action="good")
    assert s1.good_count == 1
    assert s1.index == 1
    assert s1.revealed is False

    s2 = advance_flashcard_deck(
        total=2,
        index=s1.index,
        again_count=s1.again_count,
        good_count=s1.good_count,
        easy_count=s1.easy_count,
        action="easy",
    )
    assert s2.easy_count == 1
    assert s2.index == 0

    s3 = advance_flashcard_deck(
        total=2,
        index=s2.index,
        again_count=s2.again_count,
        good_count=s2.good_count,
        easy_count=s2.easy_count,
        action="reset",
    )
    assert (s3.index, s3.again_count, s3.good_count, s3.easy_count, s3.revealed) == (0, 0, 0, 0, False)

def test_compute_deck_score():
    from study_forge.practice import compute_deck_score

    assert compute_deck_score() == 0.0
    assert compute_deck_score(again_count=4) == 25.0
    assert compute_deck_score(easy_count=3) == 100.0
    assert compute_deck_score(again_count=1, good_count=2, easy_count=1) == 68.8
