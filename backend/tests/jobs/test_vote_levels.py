import pytest

from searchjob.jobs.levels import (
    CRITERIA_KEYS,
    POINTS,
    RELIABILITY_KEYS,
    TODAY,
    check_levels,
    default_criteria_levels,
    default_reliability_levels,
    points,
)
from searchjob.jobs.vote import (
    min_score_for_vote,
    threshold_from_score,
    vote_from_score,
)


@pytest.mark.parametrize("score,vote", [(65, 7), (64, 6), (0, 1), (4, 1), (5, 1), (6, 1), (15, 2), (100, 10),
                                        (95, 10), (94, 9), (70, 7), (None, 1), (-3, 1), (140, 10)])
def test_vote_rounds_half_up(score: int | None, vote: int) -> None:
    assert vote_from_score(score) == vote  # round() di Python darebbe 6 per 65


def test_nan_score_is_vote_one() -> None:
    assert vote_from_score(float("nan")) == 1  # come voteFromScore in TypeScript


def test_min_score_is_the_first_score_with_that_vote() -> None:
    for vote in range(1, 11):
        low = min_score_for_vote(vote)
        assert vote_from_score(low) == vote
        assert low == 0 or vote_from_score(low - 1) == vote - 1


def test_old_threshold_becomes_a_vote() -> None:
    assert [threshold_from_score(x) for x in (70, 80, 65, 0, 100, None)] == [7, 8, 7, 1, 10, 7]


def test_levels_have_four_points_and_known_defaults() -> None:
    assert all(len(v) == 4 for v in POINTS.values())
    assert set(default_criteria_levels()) == set(CRITERIA_KEYS)
    assert set(default_reliability_levels()) == set(RELIABILITY_KEYS)
    assert (len(CRITERIA_KEYS), len(RELIABILITY_KEYS)) == (14, 10)


def test_default_levels_stay_within_5_points_of_today() -> None:
    levels = {**default_criteria_levels(), **default_reliability_levels()}
    for key, today in TODAY.items():
        assert abs(points(key, levels[key]) - today) <= 5, key


def test_check_levels_rejects_unknown_and_out_of_range() -> None:
    assert check_levels(None, CRITERIA_KEYS) is None
    assert check_levels({}, CRITERIA_KEYS) == {}  # vuoto non rompe nulla
    assert check_levels({"w.ct": 3}, CRITERIA_KEYS) == {"w.ct": 3}
    for bad in ({"w.ct": 4}, {"w.ct": -1}, {"w.ct": True}, {"a.old": 1}, {"x": 1}, {"w.ct": "2"}):
        with pytest.raises(ValueError):
            check_levels(bad, CRITERIA_KEYS)
