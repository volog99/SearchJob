from searchjob.jobs.geo import distance_km, find_comune


def test_distance_bergamo_dalmine_about_9km() -> None:
    d = distance_km("Bergamo", "Dalmine")
    assert d is not None and 4 <= d <= 12


def test_distance_unknown_returns_none() -> None:
    assert distance_km("Bergamo", "Paese Inventato") is None
    assert distance_km(None, "Bergamo") is None


def test_find_comune_accepts_province_suffix_and_case() -> None:
    assert find_comune("dalmine (BG)") is not None and find_comune("SERIATE")["p"] == "BG"  # type: ignore[index]
