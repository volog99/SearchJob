import pytest

from searchjob.insights.stats import decide, prob_better


def test_symmetric_case_is_half() -> None:
    assert prob_better((10, 30), (10, 30)) == pytest.approx(0.5, abs=1e-9)
    assert prob_better((0, 0), (0, 0)) == pytest.approx(0.5, abs=1e-9)


def test_clear_cases_and_complement() -> None:
    p = prob_better((5, 50), (30, 50))
    assert p > 0.999
    assert prob_better((30, 50), (5, 50)) == pytest.approx(1 - p, abs=1e-9)
    assert 0.6 < prob_better((10, 40), (14, 40)) < 0.9  # differenza piccola: incerto


@pytest.mark.parametrize(("a", "b", "expected"), [
    ((3, 14), (12, 20), "insufficient"),  # 14 < 15
    ((3, 15), (12, 15), "winner:B"),
    ((12, 20), (3, 20), "winner:A"),
    ((6, 20), (7, 20), "running"),
    ((10, 40), (11, 40), "no_difference"),  # 40 per variante senza vincitore
])
def test_decide_thresholds(a: tuple, b: tuple, expected: str) -> None:
    assert decide(a, b) == expected


def test_decide_custom_settings() -> None:
    assert decide((3, 10), (8, 10), min_n=10) == "winner:B"
    assert decide((10, 40), (14, 40), threshold=0.6) == "winner:B"
