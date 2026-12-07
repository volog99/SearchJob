"""Partita IVA e agenzie (spec Funzioni prima del collaudo §2.7). Numeri inventati, nessuna rete."""

import pytest

from searchjob.jobs.models import JobPosting
from searchjob.jobs.scam import scam_signals
from searchjob.jobs.vat import agency_name, find_vat, invalid_vat

VALID = "01234567897"  # cifra di controllo giusta
OTHER = "12345678903"
WRONG = "01234567890"


@pytest.mark.parametrize("text", [
    f"P.IVA {VALID}", f"P. IVA: {VALID}", f"Partita IVA n. {VALID}", f"p.iva IT{VALID}", f"PIVA {VALID}.",
    f"C.F./P.IVA {VALID}", f"C.F. e P.I. {VALID}", f"Partita I.V.A. {VALID}",
])
def test_find_vat_labels(text: str) -> None:
    assert find_vat(text) == VALID
    assert invalid_vat(text) is None


@pytest.mark.parametrize("text", [
    "", f"Telefono {VALID}", f"Codice annuncio {VALID}", "richiesta partita IVA", "partita IVA 2026",
    "Si richiede partita IVA. 3331234567", "P.IVA DE123456789", f"P.IVA {VALID}12345", "apri la P.I. 45 giorni",
])
def test_no_vat_and_no_false_alarm(text: str) -> None:
    assert find_vat(text) is None
    assert invalid_vat(text) is None


def test_more_numbers_takes_the_labelled_valid_one() -> None:
    text = f"Rif. 99999999999, tel 0212345678. P.IVA {WRONG} (refuso), P.IVA {OTHER}"
    assert find_vat(text) == OTHER
    assert invalid_vat(text) == WRONG


@pytest.mark.parametrize("number", [WRONG, "0123456789", "012345678901"])
def test_wrong_check_digit_or_length(number: str) -> None:
    assert find_vat(f"P.IVA {number}") is None
    assert invalid_vat(f"P.IVA {number}") == number


def _flags(description: str) -> list[str]:
    posting = JobPosting(title="Magazziniere", company="Rossi Srl", description=description)
    return scam_signals(posting, f"{posting.title} {description}")


def test_shield_flags_only_invalid_numbers() -> None:
    assert _flags(f"Rossi Srl, P.IVA {VALID}, cerca magazzinieri") == []
    assert _flags("Cerchiamo magazzinieri") == []
    [flag] = _flags(f"Rossi Srl, P.IVA {WRONG}")
    assert WRONG in flag and "non è valida" in flag


@pytest.mark.parametrize(("company", "text", "expected"), [
    ("Randstad Italia S.p.A.", "", "Randstad"),
    ("Gi Group", "", "Gi Group"),
    ("Lavoro Subito", "Agenzia per il lavoro cerca addetti", "Lavoro Subito"),
    ("Alfa", "Contratto di somministrazione di 6 mesi", "Alfa"),
    ("Alfa", "Inserimento iniziale in somministrazione.", "Alfa"),
    (None, "Agenzia per il Lavoro ricerca operai", ""),
])
def test_agency(company: str | None, text: str, expected: str) -> None:
    assert agency_name(JobPosting(company=company, description=text)) == expected


@pytest.mark.parametrize("text", [
    "Barista: somministrazione di alimenti e bevande", "Infermiere esperto in somministrazione di farmaci",
    "Addetto alla somministrazione pasti", "Lavoro in agenzia immobiliare", "",
])
def test_not_an_agency(text: str) -> None:
    assert agency_name(JobPosting(company="Bar Umanamente", description=text)) is None


def test_empty_posting() -> None:
    assert agency_name(JobPosting()) is None
