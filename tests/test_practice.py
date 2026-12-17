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
