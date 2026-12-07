"""Omonimi e vita privata (spec §5 «Omonimi», §7 «Persona»): `relevance.apply` e `relevance.screen`."""

import pytest

from searchjob.inquiry import relevance
from searchjob.inquiry.types import Evidence, Subject

COMPANY = Subject(kind="azienda", name="Acme Finta S.r.l.", domain="acme-finta.it", vat="01234567897",
                  city="Bologna")
PERSON = Subject(kind="persona", name="Mario Finto", employer="Acme Finta Srl")


def _ev(excerpt: str, site: str = "forum.example.it", url: str | None = None, title: str = "",
        category: str = "community") -> Evidence:
    return Evidence(category=category, site=site, url=url or f"https://{site}/{len(excerpt)}-{excerpt[:12]}", title=title,  # type: ignore[arg-type]
                    excerpt=excerpt)


def test_match_levels_for_a_company() -> None:
    found = relevance.apply(COMPANY, [
        _ev("Recensione di acme-finta.it: stipendi puntuali."),
        _ev("Fattura con P.IVA IT01234567897, tutto regolare."),
        _ev("Acme Finta a Bologna paga in ritardo."),
        _ev("Acme Finta? Mai sentita."),
    ])
    assert [e.match for e in found] == ["certa", "certa", "probabile", "incerta"]


def test_domain_in_the_url_is_certain_but_a_longer_number_is_not_the_vat() -> None:
    found = relevance.apply(COMPANY, [
        _ev("Una pagina qualunque.", site="acme-finta.it", url="https://www.acme-finta.it/chi-siamo"),
        _ev("Codice 9012345678971 in fondo alla pagina di Acme Finta."),
    ])
    assert [e.match for e in found] == ["certa", "incerta"]


def test_company_name_inside_another_word_is_not_a_match() -> None:
    subject = Subject(kind="azienda", name="Acme", city="Bologna")
    found = relevance.apply(subject, [_ev("Acmefinta di Bologna assume."), _ev("Acme di Bologna cerca magazzinieri per la notte.")])
    assert [e.match for e in found] == ["incerta", "probabile"]


def test_duplicates_and_similar_excerpts_are_dropped_keeping_the_order() -> None:
    text = "Acme Finta paga gli straordinari con mesi di ritardo, lo confermano in tanti."
    found = relevance.apply(COMPANY, [
        _ev(text, site="a.example.it", url="https://a.example.it/p/#x"), _ev("Acme Finta è puntuale.", site="b.example.it"),
        _ev(text + "!", site="c.example.it"), _ev("Altro testo su Acme Finta.", site="a.example.it",
                                                  url="https://a.example.it/p"),
    ])
    assert [e.site for e in found] == ["a.example.it", "b.example.it"]


def test_local_signals_stay_certain_and_untouched() -> None:
    signal = Evidence(category="annuncio", site="annuncio", excerpt="Ripubblicato spesso", match="certa")
    assert relevance.apply(COMPANY, [signal]) == [signal]


def test_person_needs_the_name_and_employer_or_a_recruiting_word() -> None:
    found = relevance.apply(PERSON, [
        _ev("Mario Finto, recruiter, mi ha fatto un colloquio corretto."),
        _ev("Mario Finto di Acme Finta ha risposto in giornata."),
        _ev("Mario Finto ha vinto la gara di bocce."),
        _ev("Un recruiter qualunque, senza nome."),
    ])
    assert [e.excerpt.split()[2] for e in found] == ["recruiter,", "di"]
    assert [e.match for e in found] == ["incerta", "probabile"]


@pytest.mark.parametrize("site", ["facebook.com", "it-it.facebook.com", "instagram.com", "tiktok.com", "x.com",
                                  "twitter.com", "paginebianche.it"])
def test_person_social_and_directory_sites_are_dropped(site: str) -> None:
    ev = _ev("Mario Finto, recruiter di Acme Finta.", site=site, url=f"https://{site}/mario")
    assert relevance.screen(PERSON, [ev]) == []


def test_person_social_site_without_url_or_with_a_short_link_is_dropped() -> None:
    ev = Evidence(category="community", site="instagram.com", url=None, excerpt="Mario Finto, recruiter.")
    short = _ev("Mario Finto, recruiter.", site="example.it", url="https://www.facebook.com/share/abc")
    assert relevance.screen(PERSON, [ev, short]) == []


@pytest.mark.parametrize("excerpt", [
    "Mario Finto, recruiter: abita in via Finta 3, indirizzo di casa noto.",
    "Mario Finto, recruiter, ha due figli e una moglie.",
    "Mario Finto, recruiter, è in malattia da mesi.",
    "Mario Finto, recruiter, frequenta la chiesa, è molto religioso.",
    "Mario Finto, recruiter, militante di un partito politico.",
    "Mario Finto, recruiter: il suo orientamento sessuale.",
    "Mario Finto, recruiter, ha problemi di salute.",
])
def test_person_private_life_is_dropped(excerpt: str) -> None:
    assert relevance.screen(PERSON, [_ev(excerpt)]) == []


@pytest.mark.parametrize("excerpt", [
    "Mario Finto, recruiter: scrivete all'indirizzo email indicato nell'annuncio.",
    "Mario Finto, HR di Acme Finta, cura la politica aziendale sulle assunzioni.",
    "Mario Finto, recruiter, corso di salute e sicurezza sul lavoro incluso.",
    "Mario Finto, selezionatore per le politiche attive del lavoro.",
    "Mario Finto, recruiter: azienda a conduzione familiare? No, multinazionale.",
])
def test_person_professional_wording_is_kept(excerpt: str) -> None:
    """Falso positivo realistico: parole vicine a quelle private ma in un contesto di lavoro."""
    assert len(relevance.screen(PERSON, [_ev(excerpt)])) == 1


def test_private_words_inside_the_name_or_employer_do_not_count() -> None:
    """Falso positivo realistico: «Chiesa» è un cognome, «Figli» e «Salute» stanno nei nomi delle aziende."""
    person = Subject(kind="persona", name="Anna Chiesa", employer="Bianchi & Figli S.r.l.")
    clinic = Subject(kind="persona", name="Luca Finto", employer="Gruppo Salute Srl")
    assert len(relevance.screen(person, [_ev("Anna Chiesa, HR di Bianchi & Figli, risponde a tutti.")])) == 1
    assert len(relevance.screen(clinic, [_ev("Luca Finto seleziona infermieri per Gruppo Salute.")])) == 1
    assert relevance.screen(person, [_ev("Anna Chiesa, recruiter, va in chiesa ogni domenica.")]) == []
    assert relevance.screen(clinic, [_ev("Luca Finto, recruiter di Gruppo Salute: la sua salute è fragile.")]) == []


def test_only_the_first_part_of_the_city_is_compared() -> None:
    subject = Subject(kind="azienda", name="Acme Finta", city="Bologna (BO)")
    other = Subject(kind="azienda", name="Acme Finta", city="San Lazzaro di Savena, Bologna")
    assert relevance.apply(subject, [_ev("Acme Finta a Bologna paga puntuale.")])[0].match == "probabile"
    assert relevance.apply(other, [_ev("Acme Finta a Bologna paga puntuale.")])[0].match == "incerta"


def test_private_words_only_filter_the_person() -> None:
    ev = _ev("Acme Finta produce prodotti per la salute della famiglia.")
    assert len(relevance.apply(COMPANY, [ev])) == 1


def test_private_word_in_the_title_counts_too() -> None:
    ev = _ev("Mario Finto, recruiter di Acme Finta.", title="Mario Finto e i suoi figli")
    assert relevance.screen(PERSON, [ev]) == []


def test_empty_subject_and_empty_list() -> None:
    assert relevance.apply(Subject(kind="azienda", name=""), []) == []
    found = relevance.apply(Subject(kind="azienda", name=""), [_ev("Qualcosa.")])
    assert [e.match for e in found] == ["incerta"]
    assert relevance.apply(Subject(kind="persona", name=""), [_ev("Qualcosa, recruiter.")]) == []
