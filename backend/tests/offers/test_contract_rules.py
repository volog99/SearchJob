"""Lettura del contratto, confronto senza AI (spec Funzioni prima del collaudo §2.4): regole con fonte, citazione
verificata sul testo del documento, voce assente = «chiedilo», mai «illegale»."""

from typing import Any

from searchjob.offers.contract_rules import evaluate

TEXT = (
    "PROPOSTA DI ASSUNZIONE. Spett.le Giulia Finta, le proponiamo l'assunzione a tempo indeterminato come "
    "magazziniera, CCNL Commercio Confcommercio, livello 4. Retribuzione annua lorda: 22.000 euro su 14 mensilità. "
    "Il periodo di prova è di 8 mesi. Orario di lavoro: 40 ore settimanali. Sede di lavoro: Borgoliveto. "
    "Ferie: 26 giorni lavorativi l'anno. Preavviso secondo il CCNL applicato. "
    "Patto di non concorrenza per 2 anni dalla cessazione del rapporto."
)


def _c(nome: str, citazione: str | None, valore: str | None = None, numero: float | None = None,
       unita: str | None = None, trovata: bool = True) -> dict[str, Any]:
    return {"nome": nome, "trovata": trovata, "valore": valore or citazione, "numero": numero, "unita": unita,
            "citazione": citazione}


EXTRACTED = {"clausole": [
    _c("ccnl", "CCNL Commercio Confcommercio", "Commercio Confcommercio"),
    _c("livello", "livello 4", "4"),
    _c("ral", "Retribuzione annua lorda: 22.000 euro", "22.000 €", 22000, "euro"),
    _c("mensilita", "su 14 mensilità", "14", 14),
    _c("durata", "a tempo indeterminato", "tempo indeterminato"),
    _c("prova", "Il periodo di prova è di 8 mesi", "8 mesi", 8, "mesi"),
    _c("preavviso", "Preavviso secondo il CCNL applicato", "secondo il CCNL"),
    _c("orario", "Orario di lavoro: 40 ore settimanali", "40 ore", 40, "ore"),
    _c("sede", "Sede di lavoro: Borgoliveto", "Borgoliveto"),
    _c("ferie", "Ferie: 26 giorni lavorativi l'anno", "26 giorni", 26, "giorni"),
    _c("non_concorrenza", "Patto di non concorrenza per 2 anni dalla cessazione del rapporto", "2 anni", 2, "anni"),
    _c("non_concorrenza_compenso", None, trovata=False),
]}


def _by_name(items: list[Any]) -> dict[str, Any]:
    return {i.name: i for i in items}


def test_long_probation_unpaid_non_compete_and_pay_below_minimum() -> None:
    items = _by_name(evaluate(EXTRACTED, TEXT))
    prova = items["prova"]
    assert prova.status == "attenzione" and "6 mesi" in prova.rule and prova.source == "D.Lgs. 104/2022, art. 7, c. 1"
    assert prova.quote == "Il periodo di prova è di 8 mesi"
    compenso = items["non_concorrenza_compenso"]
    assert compenso.status == "attenzione" and compenso.source == "Codice civile, art. 2125"
    assert items["non_concorrenza"].status == "ok"  # 2 anni: entro i 3
    assert items["non_concorrenza_luogo"].status == "attenzione"  # il luogo non è scritto
    ral = items["ral"]
    assert ral.status == "attenzione" and "minimo" in ral.rule.lower()
    assert items["ferie"].status == "ok" and items["orario"].status == "ok" and items["sede"].status == "ok"
    for item in items.values():
        assert "illegal" not in item.rule.lower()


def test_pay_above_minimum_is_ok() -> None:
    quote = "Retribuzione annua lorda: 30.000,00 euro"
    better = {"clausole": [c if c["nome"] != "ral" else _c("ral", quote, "30.000 €", 30000, "euro")
                           for c in EXTRACTED["clausole"]]}
    assert _by_name(evaluate(better, f"{TEXT} {quote}"))["ral"].status == "ok"


def test_part_time_pay_is_not_compared_with_full_time_minimum() -> None:
    quote = "Orario di lavoro: 20 ore settimanali"
    part = {"clausole": [c if c["nome"] != "orario" else _c("orario", quote, "20 ore", 20, "ore")
                         for c in EXTRACTED["clausole"]]}
    ral = _by_name(evaluate(part, f"{TEXT} {quote}"))["ral"]
    assert ral.status == "non_verificabile" and "minimo" in ral.rule


def test_invented_quote_is_not_verifiable() -> None:
    invented = {"clausole": [_c("prova", "Il periodo di prova è di 2 mesi", "2 mesi", 2, "mesi"),
                             _c("sede", "Sede di lavoro:   BORGOLIVETO", "Borgoliveto")]}
    items = _by_name(evaluate(invented, TEXT))
    assert items["prova"].status == "non_verificabile" and "non si ritrova" in items["prova"].rule
    assert items["sede"].status == "ok"  # spazi e maiuscole diversi: la frase c'è


def test_found_without_quote_is_not_verifiable() -> None:
    items = _by_name(evaluate({"clausole": [_c("sede", None, "Borgoliveto")]}, TEXT))
    assert items["sede"].status == "non_verificabile"


def test_empty_answer_asks_for_everything_and_never_breaks() -> None:
    for answer in ({}, {"clausole": []}, {"clausole": None}, {"clausole": [{"nome": "sconosciuta"}, "x", None]}):
        items = _by_name(evaluate(answer, ""))
        assert items["prova"].status == "manca" and items["prova"].rule == "Non trovato nel testo: chiedilo all'azienda"
        assert items["non_concorrenza"].status == "ok" and items["non_concorrenza"].found is False
        assert "non_concorrenza_compenso" not in items  # senza patto non si chiede il suo compenso


def test_fixed_term_probation_follows_the_proportional_rule() -> None:
    text = "Contratto a tempo determinato di 4 mesi. Periodo di prova: 30 giorni."
    answer = {"clausole": [_c("durata", "a tempo determinato di 4 mesi", "4 mesi", 4, "mesi"),
                           _c("prova", "Periodo di prova: 30 giorni", "30 giorni", 30, "giorni")]}
    prova = _by_name(evaluate(answer, text))["prova"]
    assert prova.status == "attenzione" and prova.source == "D.Lgs. 104/2022, art. 7, c. 2"
    ok = {"clausole": [answer["clausole"][0], _c("prova", "Periodo di prova: 8 giorni", "8 giorni", 8, "giorni")]}
    assert _by_name(evaluate(ok, text.replace("30 giorni", "8 giorni")))["prova"].status == "ok"


def test_hours_holidays_term_and_long_non_compete() -> None:
    text = ("Orario: 50 ore settimanali. Ferie: 3 settimane. Durata 18 mesi. Patto di non concorrenza di 4 anni "
            "in tutta Italia con un compenso di 200 euro al mese.")
    answer = {"clausole": [_c("orario", "Orario: 50 ore settimanali", "50 ore", 50, "ore"),
                           _c("ferie", "Ferie: 3 settimane", "3 settimane", 3, "settimane"),
                           _c("durata", "Durata 18 mesi", "18 mesi", 18, "mesi"),
                           _c("non_concorrenza", "Patto di non concorrenza di 4 anni", "4 anni", 4, "anni"),
                           _c("non_concorrenza_luogo", "in tutta Italia", "Italia"),
                           _c("non_concorrenza_compenso", "con un compenso di 200 euro al mese", "200 €/mese")]}
    items = _by_name(evaluate(answer, text))
    assert items["orario"].status == "attenzione" and "48" in items["orario"].rule
    assert items["ferie"].status == "attenzione" and items["ferie"].source == "D.Lgs. 66/2003, art. 10"
    assert items["durata"].status == "attenzione" and "12 mesi" in items["durata"].rule
    assert items["non_concorrenza"].status == "attenzione" and "3 anni" in items["non_concorrenza"].rule
    assert items["non_concorrenza_compenso"].status == "ok" and items["non_concorrenza_luogo"].status == "ok"
