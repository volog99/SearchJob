"""Ruoli vicini dalla classificazione ESCO in locale (spec connettori e carriera §2.5): nessuna rete, nessuna AI."""

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from searchjob.jobs import esco
from searchjob.jobs.related_roles import related_roles

FIX = Path(__file__).parents[1] / "fixtures" / "esco_vicini"


def _use(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", folder)
    esco.load_index.cache_clear()
    esco.load_relations.cache_clear()


@pytest.fixture()
def vicini(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    _use(monkeypatch, FIX)
    yield
    esco.load_index.cache_clear()  # gli indici finti non restano in cache per gli altri test
    esco.load_relations.cache_clear()


def _profile(sheet: dict | None = None, preferences: dict | None = None) -> SimpleNamespace:
    return SimpleNamespace(sheet=sheet, preferences=preferences)


@pytest.mark.usefixtures("vicini")
def test_neighbours_ranked_by_shared_skills() -> None:
    out = related_roles(_profile(preferences={"roles_wanted": ["Magazziniere"]}))
    assert out.status == "ok" and out.occupation == "magazziniere" and out.role == "Magazziniere"
    assert [(r.label, r.affinity) for r in out.items] == [("addetto alle spedizioni", 60), ("carrellista", 50)]
    spedizioni, carrellista = out.items
    assert spedizioni.shared == ["Microsoft Excel", "preparare gli ordini", "usare lettori di codici a barre"]
    assert spedizioni.missing == ["compilare documenti di trasporto"]
    assert carrellista.missing == ["utilizzare carrelli elevatori"]
    assert carrellista.uri == "http://data.europa.eu/esco/occupation/finto-car"
    # cuoco e autista non hanno competenze in comune: non sono vicini
    assert {r.label for r in out.items} == {"addetto alle spedizioni", "carrellista"}


@pytest.mark.usefixtures("vicini")
def test_sheet_skills_count_as_owned_and_known_courses_for_the_missing() -> None:
    sheet = {"skills": [{"name": "Patentino muletto"}]}  # sinonimo ESCO di «utilizzare carrelli elevatori»
    out = related_roles(_profile(sheet, {"roles_wanted": ["magazziniere"], "zone": "Bergamo"}))
    carrellista = out.items[0]
    assert (carrellista.label, carrellista.affinity, carrellista.missing) == ("carrellista", 75, [])
    assert carrellista.courses == []  # nessuna lacuna, nessun corso
    plain = related_roles(_profile(preferences={"roles_wanted": ["magazziniere"], "zone": "Bergamo"}))
    courses = next(r for r in plain.items if r.label == "carrellista").courses
    assert courses and "muletto" in courses[0].name.lower() and "Bergamo" in courses[0].url
    # solo i corsi specifici della lacuna, non l'elenco generale ripetuto per ogni ruolo
    assert all("GOL" not in c.name for c in courses)


@pytest.mark.usefixtures("vicini")
def test_role_from_synonym_title_or_experience_and_explicit_choice() -> None:
    by_title = related_roles(_profile({"basics": {"label": "Mulettista esperto"}}))
    assert by_title.occupation == "carrellista" and by_title.candidates == ["Mulettista esperto"]
    by_work = related_roles(_profile({"work": [{"name": "Ditta", "position": "Spedizioniere"}]}))
    assert by_work.occupation == "addetto alle spedizioni"
    chosen = related_roles(_profile(preferences={"roles_wanted": ["Cuoco", "Magazziniere"]}), role="Magazziniere")
    assert chosen.occupation == "magazziniere" and chosen.candidates == ["Cuoco", "Magazziniere"]
    first_known = related_roles(_profile(preferences={"roles_wanted": ["Astronauta", "Carrellista"]}))
    assert first_known.role == "Carrellista"


@pytest.mark.usefixtures("vicini")
@pytest.mark.parametrize("profile", [_profile(), _profile({}, {}), _profile({"basics": {"label": "  "}}, {"roles_wanted": []})])
def test_empty_profile_explains_what_to_add(profile: SimpleNamespace) -> None:
    out = related_roles(profile)
    assert out.status == "no_role" and out.items == [] and "Preferenze" in out.message


@pytest.mark.usefixtures("vicini")
def test_unknown_role_and_role_without_neighbours() -> None:
    out = related_roles(_profile(preferences={"roles_wanted": ["Astronauta"]}))
    assert out.status == "unknown_role" and "Astronauta" in out.message and out.items == []
    lonely = related_roles(_profile(preferences={"roles_wanted": ["cuoco"]}))
    assert lonely.status == "ok" and lonely.items == [] and "Nessun ruolo vicino" in lonely.message


def test_without_esco_files_nothing_breaks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _use(monkeypatch, tmp_path)
    out = related_roles(_profile(preferences={"roles_wanted": ["Magazziniere"]}))
    assert out.status == "no_esco" and "esco_download.py" in out.message and out.items == []
    esco.load_index.cache_clear()
    esco.load_relations.cache_clear()


def test_old_esco_install_without_relations_asks_to_reinstall(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("occupations_it.csv", "skills_it.csv"):
        (tmp_path / name).write_bytes((FIX / name).read_bytes())
    _use(monkeypatch, tmp_path)
    out = related_roles(_profile(preferences={"roles_wanted": ["Magazziniere"]}))
    assert out.status == "no_relations" and "esco_download.py" in out.message
    assert esco.load_relations() is None
    esco.load_index.cache_clear()
    esco.load_relations.cache_clear()
