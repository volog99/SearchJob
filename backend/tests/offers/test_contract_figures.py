"""Rilievi del revisore sulla lettura del contratto: la cifra del giudizio sta nella frase citata, «trovato» solo con
citazione verificata, part-time senza ore, un anno = 12 mesi, testo tagliato senza falsi «manca»."""

from typing import Any

import pytest

from searchjob.offers.contract_rules import evaluate

from .test_contract_rules import EXTRACTED, TEXT, _by_name, _c

PAY = [c for c in EXTRACTED["clausole"] if c["nome"] in ("ccnl", "livello", "ral")]


def _one(nome: str, quote: str, numero: float, unita: str, valore: str = "valore dell'AI") -> Any:
    return _by_name(evaluate({"clausole": [_c(nome, quote, valore, numero, unita)]}, quote))[nome]


@pytest.mark.parametrize(("nome", "quote", "numero", "unita"), [
    ("prova", "Il periodo di prova è di 8 mesi", 2, "mesi"),  # cifra diversa da quella citata
    ("prova", "Il periodo di prova è di 8 mesi", 8, "giorni"),  # unità diversa
    ("prova", "Un periodo di prova di 8 mesi", 1, "mesi"),  # l'articolo non è la cifra
    ("ral", "Retribuzione annua lorda: 22.000 euro", 32000, "euro"),
    ("orario", "Orario di lavoro: 40 ore settimanali", 30, "ore"),
    ("ferie", "Ferie secondo il CCNL", 26, "giorni"),
])
def test_figure_missing_from_the_quote_is_not_judged(nome: str, quote: str, numero: float, unita: str) -> None:
    item = _one(nome, quote, numero, unita)
    assert item.status == "non_verificabile" and "cifra" in item.rule and item.value is None
    assert item.found and item.quote == quote


@pytest.mark.parametrize(("nome", "quote", "numero", "unita"), [
    ("prova", "Prova di sei mesi", 6, "mesi"),
    ("prova", "Periodo di prova: 60 (sessanta) giorni di calendario", 60, "giorni"),
    ("prova", "Durata della prova: mesi 3", 3, "mesi"),
    ("ferie", "Ferie: 26 giorni lavorativi", 26, "giorni"),
    ("non_concorrenza", "Il patto vale per un anno", 1, "anni"),
    ("orario", "Orario: 40h", 40, "ore"),
])
def test_figure_written_in_words_or_other_forms_is_accepted(nome: str, quote: str, numero: float,
                                                            unita: str) -> None:
    assert _one(nome, quote, numero, unita).status == "ok"


def test_unverified_term_or_hours_do_not_clear_probation_and_pay() -> None:
    text = f"{TEXT} Contratto a termine. Periodo di prova: 30 giorni."
    answer = {"clausole": [_c("durata", "Contratto a termine", "4 mesi", 4, "mesi"),
                           _c("prova", "Periodo di prova: 30 giorni", "30 giorni", 30, "giorni"), *PAY,
                           _c("orario", "frase inventata di 40 ore", "40 ore", 40, "ore")]}
    items = _by_name(evaluate(answer, text))
    assert items["prova"].status == "non_verificabile" and items["ral"].status == "non_verificabile"


def test_found_only_with_a_verified_quote_and_invented_patto_asks_nothing() -> None:
    items = _by_name(evaluate({"clausole": [_c("non_concorrenza", "frase inventata di 2 anni", "2", 2, "anni")]}, TEXT))
    assert items["non_concorrenza"].found is False and items["non_concorrenza"].status == "non_verificabile"
    assert "non_concorrenza_compenso" not in items


@pytest.mark.parametrize(("nome", "quote"), [("orario", "Orario di lavoro part-time"),
                                             ("durata", "contratto part time a tempo indeterminato")])
def test_part_time_without_hours_is_not_compared_with_full_time_minimum(nome: str, quote: str) -> None:
    answer = {"clausole": [*PAY, _c(nome, quote)]}
    assert _by_name(evaluate(answer, f"{TEXT} {quote}"))["ral"].status == "non_verificabile"


@pytest.mark.parametrize(("quote", "numero", "unita"), [("Durata 1 anno", 1, "anni"), ("Durata di 12 mesi", 12, "mesi"),
                                                        ("Durata di 365 giorni", 365, "giorni")])
def test_one_year_term_is_not_over_twelve_months(quote: str, numero: float, unita: str) -> None:
    assert _one("durata", quote, numero, unita).status == "ok"


def test_truncated_text_never_says_missing() -> None:
    quote = "Periodo di prova: 30 giorni"
    items = evaluate({"clausole": [_c("prova", quote, "30 giorni", 30, "giorni")]}, quote, truncated=True)
    assert "manca" not in {i.status for i in items}
    by_name = _by_name(items)
    assert by_name["preavviso"].status == "non_verificabile" and "prima parte" in by_name["preavviso"].rule
    assert by_name["non_concorrenza"].status == "non_verificabile"  # «nessun patto» non si può dire
    assert by_name["prova"].status == "non_verificabile"  # la durata può stare nella parte non letta


def test_quote_matches_whole_words_only() -> None:
    item = _by_name(evaluate({"clausole": [_c("prova", "6 mesi", "6 mesi", 6, "mesi")]}, "Prova di 16 mesi"))["prova"]
    assert item.status == "non_verificabile" and item.found is False


def test_minimum_is_compared_with_the_quoted_words_not_the_values_of_the_ai() -> None:
    wrong = {"ccnl": "Metalmeccanici", "livello": "1", "orario": "part-time 20 ore"}
    answer = {"clausole": [{**c, "valore": wrong.get(c["nome"], c["valore"])} for c in EXTRACTED["clausole"]]}
    ral = _by_name(evaluate(answer, TEXT))["ral"]
    assert ral.status == "attenzione" and "Confcommercio), livello 4" in ral.rule
