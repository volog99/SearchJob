"""Partita IVA e agenzie (spec Funzioni prima del collaudo §2.7). Numeri inventati, nessuna rete."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from searchjob.core import extcache
from searchjob.jobs.models import JobPosting
from searchjob.jobs.scam import scam_signals
from searchjob.jobs.vat import (
    agency_name,
    cached_check,
    check_vat,
    find_vat,
    invalid_vat,
    name_differs,
)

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
    f"P.IVA/C.F. {VALID}", f"P.IVA e C.F. {VALID}", f"Partita IVA e Codice Fiscale: {VALID}", f"P.I. {VALID}",
    f"VAT IT{VALID}", f"P.IVA IT-{VALID}", "P.IVA 0123 456 7897", "P.IVA 01234567 897",
    f"P.IVA {VALID} 20100 Milano",
])
def test_find_vat_more_forms(text: str) -> None:
    assert find_vat(text) == VALID
    assert invalid_vat(text) is None


@pytest.mark.parametrize("text", [
    f"A.P.I. {VALID}", f"VAT {VALID}", f"PRIVATE IT{VALID}", "P.I. 2026 2027", "P.IVA 333 123 4567",
    "P.IVA 0123 456 7890", f"PI {VALID}", "richiesta partita IVA e codice fiscale, 2 anni",
])
def test_more_forms_no_false_alarm(text: str) -> None:
    assert find_vat(text) is None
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


@pytest.mark.parametrize("text", [
    "P.IVA 0212345678", "P.IVA 12345678 897 654", "P.IVA 1234567890 12", f"P.IVA {VALID[:8]} {VALID[8:]}9",
])
def test_landline_or_split_number_is_not_flagged(text: str) -> None:
    assert invalid_vat(text) is None


def test_wrong_number_followed_by_postcode_is_still_flagged() -> None:
    assert invalid_vat(f"P.IVA {WRONG} 20100 Milano") == WRONG


@pytest.mark.parametrize("value", ["ciao", {"status": "boh"}, {}, None])
def test_broken_cache_is_ignored(value: object) -> None:
    extcache.write("vies", VALID, value)
    assert cached_check(VALID) is None
    assert check_vat(VALID, client=_vies({}, 503)).status == "occupato"


@pytest.mark.parametrize("number", [WRONG, "1234567890", "012345678901"])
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


def _vies(payload: object, status: int = 200, calls: list | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(str(request.url))
        return httpx.Response(status, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def _cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extcache, "ROOT", tmp_path)


LISTED = {"isValid": True, "userError": "VALID", "name": "ROSSI SRL", "address": "VIA FINTA 1 \n20100 MILANO MI\n"}


def test_listed_then_cached() -> None:
    calls: list[str] = []
    check = check_vat(VALID, client=_vies(LISTED, calls=calls))
    assert (check.status, check.name, check.city) == ("iscritta_vies", "ROSSI SRL", "MILANO")
    assert calls == [f"https://ec.europa.eu/taxation_customs/vies/rest-api/ms/IT/vat/{VALID}"]
    again = check_vat(VALID, client=_vies({}, calls=calls))
    assert again.status == "iscritta_vies" and len(calls) == 1
    assert cached_check(VALID) == again


def test_not_listed_is_neutral() -> None:
    answer = {"isValid": False, "userError": "INVALID", "name": "---", "address": "---"}
    check = check_vat(VALID, client=_vies(answer))
    assert (check.status, check.name, check.city) == ("non_iscritta_vies", None, None)
    assert _flags(f"P.IVA {VALID}") == []


@pytest.mark.parametrize(("payload", "status"), [
    ({"isValid": False, "userError": "MS_MAX_CONCURRENT_REQ"}, 200),
    ({"isValid": False, "userError": "MS_UNAVAILABLE"}, 200),
    ({}, 200), ([], 200), ({"errore": 1}, 503),
])
def test_busy_is_not_an_answer(payload: object, status: int) -> None:
    assert check_vat(VALID, client=_vies(payload, status)).status == "occupato"
    assert cached_check(VALID) is None  # «occupato» non si conserva


def test_network_down_and_stale_answer() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("giù", request=request)

    client = httpx.Client(transport=httpx.MockTransport(down))
    assert check_vat(VALID, client=client).status == "occupato"
    old = datetime.now(UTC) - timedelta(days=40)
    extcache.write("vies", VALID, {"status": "iscritta_vies", "name": "ROSSI SRL", "city": None}, now=old)
    stale = check_vat(VALID, client=client)
    assert stale.status == "iscritta_vies" and stale.checked_at == old and cached_check(VALID) is None
    assert stale.stale and not check_vat(VALID, client=_vies(LISTED)).stale


def test_wrong_number_never_leaves() -> None:
    calls: list[str] = []
    with pytest.raises(ValueError, match="non è valida"):
        check_vat(WRONG, client=_vies(LISTED, calls=calls))
    assert calls == []


@pytest.mark.parametrize(("company", "name", "expected"), [
    ("Rossi", "ROSSI S.R.L.", False), ("Bianchi Spa", "ROSSI SRL", True), (None, "ROSSI SRL", False),
    ("Rossi", None, False), ("Gruppo Rossi Italia", "ROSSI LOGISTICA SPA", False),
])
def test_name_differs(company: str | None, name: str | None, expected: bool) -> None:
    assert name_differs(company, name) is expected
