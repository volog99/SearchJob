from collections.abc import Iterator
from pathlib import Path

import pytest

from searchjob.jobs import esco

FIX = Path(__file__).parents[1] / "fixtures" / "esco"


@pytest.fixture()
def index(monkeypatch: pytest.MonkeyPatch) -> Iterator[esco.EscoIndex]:
    monkeypatch.setattr(esco, "ESCO_DIR", FIX)
    esco.load_index.cache_clear()
    idx = esco.load_index()
    assert idx is not None
    yield idx
    esco.load_index.cache_clear()  # l'indice finto non deve restare in cache per gli altri test


@pytest.mark.usefixtures("index")
def test_synonyms_from_alt_labels() -> None:
    assert esco.synonyms("Magazziniere") == ["addetto al magazzino", "magazziniera", "operatore di magazzino",
                                             "addetta al magazzino"]
    assert esco.synonyms("mulettista")[0] == "carrellista"  # da un sinonimo si arriva all'etichetta principale
    assert len(esco.synonyms("carrellista")) == 8 and "carrellista" not in esco.synonyms("carrellista")
    assert esco.synonyms("astronauta") == [] and esco.synonyms("") == []


@pytest.mark.usefixtures("index")
def test_skill_group() -> None:
    assert esco.skill_group("Patentino muletto") == "utilizzare carrelli elevatori"
    assert esco.skill_group("EXCEL") == "Microsoft Excel"
    assert esco.skill_group("saldatura") is None


def test_missing_index_returns_none_and_fallback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)
    esco.load_index.cache_clear()
    assert esco.load_index() is None
    assert esco.synonyms("magazziniere") == [] and esco.skill_group("excel") is None
    assert esco.occupation_uri("magazziniere") is None
    esco.load_index.cache_clear()


@pytest.mark.usefixtures("index")
def test_occupation_uri_from_label_or_synonym() -> None:
    assert esco.occupation_uri("Magazziniere") == "http://data.europa.eu/esco/occupation/finto-1"
    assert esco.occupation_uri("mulettista") == "http://data.europa.eu/esco/occupation/finto-2"
    assert esco.occupation_uri("astronauta") is None and esco.occupation_uri("") is None


@pytest.mark.usefixtures("index")
def test_ats_filter_uses_synonyms() -> None:
    from searchjob.jobs.sources.ats import expand_roles, matches_roles

    roles = expand_roles(["Carrellista"])
    assert matches_roles("Mulettista turno notte", roles) and not matches_roles("Contabile", roles)
