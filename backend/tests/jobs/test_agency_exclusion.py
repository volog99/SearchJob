"""Agenzie escluse (piano di miglioramento, Fase 6): dal catalogo o scritte a mano, preferenze vuote = nessun effetto."""

from searchjob.jobs.models import JobPosting
from searchjob.jobs.rules import hard_exclusions
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

SHEET = Sheet()


def _job(**kw: str | None) -> JobPosting:
    return JobPosting(title="Magazziniere", **kw)  # type: ignore[arg-type]


def test_agency_from_catalog_matches_company_or_site() -> None:
    prefs = Preferences(agencies_excluded=["Gi Group"])
    assert hard_exclusions(_job(company="GI GROUP S.p.A."), prefs, SHEET) == ["Agenzia esclusa: Gi Group"]
    assert hard_exclusions(_job(company="Ditta cliente", url="https://www.gigroup.it/offerta/123"), prefs, SHEET) \
        == ["Agenzia esclusa: Gi Group"]
    assert hard_exclusions(_job(company="Logistica Nord", url="https://lavoro.esempio.it/1"), prefs, SHEET) == []


def test_agency_typed_by_hand_and_old_text() -> None:
    prefs = Preferences.model_validate({"agencies_excluded": "Agenzia Lavoro Bianchi, "})
    assert prefs.agencies_excluded == ["Agenzia Lavoro Bianchi"]
    assert hard_exclusions(_job(company="agenzia lavoro bianchi srl"), prefs, SHEET) == \
        ["Agenzia esclusa: Agenzia Lavoro Bianchi"]


def test_empty_preferences_and_short_names_do_not_break() -> None:
    assert hard_exclusions(_job(), Preferences(), SHEET) == []
    assert hard_exclusions(_job(company=None, url=None), Preferences(agencies_excluded=["", "  "]), SHEET) == []
    assert Preferences.model_validate({"agencies_excluded": None}).agencies_excluded == []
    # nomi brevi: niente confronto sull'indirizzo del sito («Ali» non è in «www.alimentari.it»)
    assert hard_exclusions(_job(company="Forno", url="https://www.alimentari.it"), Preferences(agencies_excluded=["Ali"]),
                           SHEET) == []


def test_agency_names_match_whole_words_and_whole_host_labels() -> None:
    cases = [("Umana", "Humana Italia", "https://www.humana.it/1"), ("Gi Group", "Luigi Group", "https://luigigroup.it"),
             ("Ali", "Alimentari Rossi", "https://alimentarirossi.it")]
    for agency, company, url in cases:
        assert hard_exclusions(_job(company=company, url=url), Preferences(agencies_excluded=[agency]), SHEET) == []
    assert hard_exclusions(_job(company="Ditta", url="https://lavoro.gi-group.it/1"),
                           Preferences(agencies_excluded=["Gi Group"]), SHEET) == ["Agenzia esclusa: Gi Group"]
