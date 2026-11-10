"""Cataloghi `lingue` e `patenti` per il Profilo (lavori rimandati R3)."""

import pytest

from searchjob.catalog import registry

ART_116 = ["AM", "A1", "A2", "A", "B1", "B", "BE", "C1", "C1E", "C", "CE", "D1", "D1E", "D", "DE"]


@pytest.mark.parametrize(("q", "label"), [("ingl", "Inglese"), ("English", "Inglese"), ("romeno", "Rumeno"),
                                          ("lingua dei segni", "Lingua dei segni italiana (LIS)"), ("fars", "Persiano")])
def test_lingue_found_by_name_or_synonym(q: str, label: str) -> None:
    labels = [r.label for r in registry.query("lingue", q, 10).items]
    assert label in labels


def test_patenti_has_every_category_of_art_116_with_description() -> None:
    items = registry.query("patenti", "", 50).items
    assert [i.id for i in items if i.id in ART_116] and {i.id for i in items} == set(ART_116)
    assert all(i.description for i in items)
