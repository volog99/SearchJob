"""Verifica locale delle frasi della sintesi (spec indagine §6.3, §12 «Fedeltà»)."""

from datetime import date

from searchjob.inquiry.fidelity import check
from searchjob.inquiry.types import (
    Alarm,
    Evidence,
    Report,
    Sections,
    SectionSentence,
    Sentence,
)


def _ev(n: int, excerpt: str, match: str = "certa", **extra: object) -> Evidence:
    return Evidence(n=n, category="dipendenti", site="forum-finto.it", excerpt=excerpt, match=match,  # type: ignore[arg-type]
                    **extra)  # type: ignore[arg-type]


EVIDENCE = [
    _ev(1, "Lo stipendio arriva sempre in ritardo di due mesi, ci hanno pagato 1.200 euro su 1.500."),
    _ev(2, "Anche a me stipendi in ritardo da marzo 2025."),
    _ev(3, "Valutazione media 3,4/5 su Trustpilot."),
    _ev(4, "Ambiente sereno, non è una truffa e nessun ritardo nei pagamenti."),
    _ev(5, "Hanno fatto causa al datore per gli straordinari.", match="incerta"),
    _ev(6, "Mi hanno chiesto soldi per il corso: una truffa."),
    _ev(7, "Ex dipendente: hanno fatto causa all'azienda in tribunale.", match="probabile"),
]


def _run(**parts: object) -> tuple[Report, list[str]]:
    return check(Report(**parts), EVIDENCE)  # type: ignore[arg-type]


def test_sentence_with_missing_source_is_removed() -> None:
    report, reasons = _run(giudizio=[Sentence(frase="Ambiente sereno.", fonti=[4]),
                                     Sentence(frase="Clima pessimo.", fonti=[4, 99])])
    assert [s.frase for s in report.giudizio] == ["Ambiente sereno."]
    assert report.tolte == 1 and len(reasons) == 1 and "99" in reasons[0]


def test_number_not_in_cited_excerpt_is_removed() -> None:
    report, _ = _run(giudizio=[Sentence(frase="Pagati 1.200 euro su 1.500.", fonti=[1]),
                               Sentence(frase="Pagati 1.800 euro.", fonti=[1]),
                               Sentence(frase="Ritardi dal 2025.", fonti=[2]),
                               Sentence(frase="Ritardi dal 2023.", fonti=[2])])
    assert [s.frase for s in report.giudizio] == ["Pagati 1.200 euro su 1.500.", "Ritardi dal 2025."]
    assert report.tolte == 2


def test_decimal_comma_equals_dot() -> None:
    report, _ = _run(sezioni=Sections(clienti=[SectionSentence(frase="Voto medio 3.4 su 5.", fonti=[3])]))
    assert len(report.sezioni.clienti) == 1 and report.tolte == 0


def test_number_from_the_evidence_date_and_rating_is_accepted() -> None:
    extra = [_ev(8, "Recensione positiva.", published_at=date(2026, 3, 2), rating=4.5)]
    report, _ = check(Report(giudizio=[Sentence(frase="Nel 2026 voto 4,5.", fonti=[8])]), extra)
    assert len(report.giudizio) == 1


def test_count_of_sources_allowed_only_up_to_the_cited_ones() -> None:
    report, _ = _run(giudizio=[Sentence(frase="2 dipendenti parlano di ritardi.", fonti=[1, 2]),
                               Sentence(frase="5 dipendenti parlano di ritardi.", fonti=[1, 2]),
                               Sentence(frase="Ritardi del 30%.", fonti=[1, 2])])
    assert [s.frase for s in report.giudizio] == ["2 dipendenti parlano di ritardi."]


def test_alarm_word_needs_a_cited_excerpt_without_negation() -> None:
    report, _ = _run(allarmi=[Alarm(tipo="truffa", frase="Segnalata una truffa.", fonti=[4]),
                              Alarm(tipo="stipendi_in_ritardo", frase="Stipendi in ritardo.", fonti=[4])])
    assert report.allarmi == [] and report.tolte == 2


def test_alarm_keyword_in_any_sentence_needs_confirmation() -> None:
    report, _ = _run(giudizio=[Sentence(frase="Si parla di licenziamenti.", fonti=[1]),
                               Sentence(frase="Si parla di stipendi in ritardo.", fonti=[1])])
    assert [s.frase for s in report.giudizio] == ["Si parla di stipendi in ritardo."]


def test_negated_alarm_word_in_the_sentence_is_not_an_accusation() -> None:
    report, _ = _run(giudizio=[Sentence(frase="Nessuna truffa segnalata, ambiente sereno.", fonti=[4])])
    assert len(report.giudizio) == 1


def test_single_source_alarm_becomes_isolated() -> None:
    report, _ = _run(allarmi=[Alarm(tipo="truffa", frase="Chiedono soldi per il corso.", fonti=[6]),
                              Alarm(tipo="stipendi_in_ritardo", frase="Stipendi in ritardo.", fonti=[1, 2])])
    assert [(a.tipo, a.isolata) for a in report.allarmi] == [("truffa", True), ("stipendi_in_ritardo", False)]


def test_alarm_with_only_uncertain_evidence_is_removed() -> None:
    report, _ = _run(allarmi=[Alarm(tipo="cause", frase="Hanno fatto causa al datore.", fonti=[5])])
    assert report.allarmi == [] and report.tolte == 1


def test_uncertain_sources_are_dropped_from_alarms() -> None:
    report, _ = _run(allarmi=[Alarm(tipo="cause", frase="Hanno fatto causa all'azienda.", fonti=[5, 7])])
    assert len(report.allarmi) == 1 and report.allarmi[0].fonti == [7] and report.allarmi[0].isolata


def test_alarm_kind_must_be_confirmed_even_without_keyword_in_the_sentence() -> None:
    report, _ = _run(allarmi=[Alarm(tipo="crisi", frase="Situazione difficile.", fonti=[1, 2])])
    assert report.allarmi == []


def test_because_of_is_not_a_lawsuit() -> None:
    """Falso positivo: «a causa del» non è una causa in tribunale e non chiede conferme."""
    report, _ = _run(giudizio=[Sentence(frase="Ritardi a causa del cambio di gestione.", fonti=[1])])
    assert len(report.giudizio) == 1


def test_placeholder_number_is_not_a_fact() -> None:
    report, _ = _run(giudizio=[Sentence(frase="<PERSONA_1> recluta con stipendi in ritardo.", fonti=[1])])
    assert len(report.giudizio) == 1


def test_empty_report_and_empty_evidence() -> None:
    report, reasons = check(Report(), [])
    assert report == Report() and reasons == []
    report, _ = check(Report(giudizio=[Sentence(frase="Ambiente sereno.", fonti=[1])]), [])
    assert report.giudizio == [] and report.tolte == 1


def test_previous_removals_add_up() -> None:
    report, _ = check(Report(giudizio=[Sentence(frase="Clima teso.", fonti=[9])], tolte=2), EVIDENCE)
    assert report.tolte == 3


def test_dot_is_dropped_only_for_thousands() -> None:
    """«1.200» = «1200», ma «4,2» non è «42»."""
    evidence = [_ev(1, "Voto 4,2 su 5, pagati 1.200 euro.")]
    report, _ = check(Report(giudizio=[Sentence(frase="Voto 42.", fonti=[1]),
                                       Sentence(frase="Pagati 1200 euro.", fonti=[1])]), evidence)
    assert [s.frase for s in report.giudizio] == ["Pagati 1200 euro."]


def test_day_and_month_of_the_evidence_count_only_inside_a_date() -> None:
    evidence = [_ev(1, "Recensione positiva.", published_at=date(2026, 3, 2))]
    report, _ = check(Report(giudizio=[Sentence(frase="Recensione del 02/03/2026.", fonti=[1]),
                                       Sentence(frase="Recensione del 03/2026.", fonti=[1]),
                                       Sentence(frase="Recensione del 05/03/2026.", fonti=[1]),
                                       Sentence(frase="3 dipendenti contenti.", fonti=[1]),
                                       Sentence(frase="Voto 2 su 10.", fonti=[1])]), evidence)
    assert [s.frase for s in report.giudizio] == ["Recensione del 02/03/2026.", "Recensione del 03/2026."]


def test_root_that_starts_with_a_negation_is_never_negated() -> None:
    """«stipendi non pagati» dopo un altro «non» resta un'accusa (e la conferma)."""
    evidence = [_ev(1, "Da tre mesi non arriva nulla: stipendi non pagati."), _ev(2, "Ambiente sereno.")]
    report, _ = check(Report(allarmi=[Alarm(tipo="stipendi_in_ritardo", frase="Stipendi non pagati.", fonti=[1])],
                             giudizio=[Sentence(frase="Stipendi mai pagati, nessun ritardo.", fonti=[2])]), evidence)
    assert len(report.allarmi) == 1 and report.giudizio == []
