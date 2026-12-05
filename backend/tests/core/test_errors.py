"""Errori tecnici → frasi in italiano: mai il nome di un'eccezione («ConnectError») in un messaggio per l'utente."""

import re
from pathlib import Path

import httpx
import pytest

from searchjob.core.errors import friendly
from searchjob.core.vault import VaultLocked


class DDGSException(Exception):  # stesso nome della libreria ddgs: si riconosce dal nome
    pass


def _status(code: int) -> httpx.HTTPStatusError:
    req = httpx.Request("GET", "https://esempio.test")
    return httpx.HTTPStatusError("x", request=req, response=httpx.Response(code, request=req))


@pytest.mark.parametrize(("exc", "words"), [
    (httpx.ConnectError("[Errno 11001] getaddrinfo failed"), "raggiungibile"),
    (httpx.ReadTimeout("timed out"), "in tempo"),
    (TimeoutError(), "in tempo"),
    (_status(401), "accesso rifiutato"),
    (_status(429), "troppe richieste"),
    (_status(503), "problema"),
    (DDGSException("ratelimit"), "riprova più tardi"),
    (VaultLocked(), "Sblocca la cassaforte"),
    (KeyError("boom"), "errore imprevisto"),
])
def test_friendly_is_italian_without_class_names(exc: BaseException, words: str) -> None:
    text = friendly(exc)
    assert words in text
    assert type(exc).__name__ not in text
    assert not re.search(r"[A-Z]\w*(Error|Exception)\b", text)


def test_own_runtime_error_keeps_its_italian_message() -> None:
    assert friendly(RuntimeError("Adzuna: chiave mancante"), ours=True) == "Adzuna: chiave mancante"
    assert "ratelimit" not in friendly(RuntimeError("ratelimit"))  # testo di una libreria: non passa


def test_no_exception_name_in_user_messages() -> None:
    """Il nome della classe resta nel log, non nei testi per l'utente (errori.md, regola 165)."""
    root = Path(__file__).resolve().parents[2] / "searchjob"
    # strumenti tecnici; il monitor mostra la classe (mai il messaggio) solo all'amministratore, nel dettaglio
    allowed = {"assistant/devmode/run.py","connectors/mcp_client.py", "documents/mrz/image.py", "monitor/failures.py"}
    found = [
        f"{p.relative_to(root).as_posix()}:{n}"
        for p in root.rglob("*.py") if p.relative_to(root).as_posix() not in allowed
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if "type(exc).__name__" in line and not re.search(r"\blog\w*\.", line)
    ]
    assert found == []


def test_log_line_never_carries_the_query_string(caplog: pytest.LogCaptureFixture) -> None:
    """La chiave di un servizio passata nell'indirizzo non finisce nel registro (analisi S10)."""
    import logging

    import httpx

    from searchjob.core import errors

    request = httpx.Request("GET", "https://api.adzuna.com/v1/api/jobs/it/search/1?app_id=ID-FINTO&app_key=CHIAVE-FINTA")
    exc = httpx.HTTPStatusError("Client error '401 Unauthorized' for url '" + str(request.url) + "'",
                                request=request, response=httpx.Response(401, request=request))
    with caplog.at_level(logging.INFO):
        errors.friendly(exc)
    assert "api.adzuna.com/v1/api/jobs/it/search/1" in caplog.text
    assert "CHIAVE-FINTA" not in caplog.text and "ID-FINTO" not in caplog.text


def test_smtp_refusals_say_what_to_check() -> None:
    import smtplib

    auth = friendly(smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted"))
    assert "password per le app" in auth and "535" not in auth
    refused = friendly(smtplib.SMTPRecipientsRefused({"x@example.com": (550, b"no such user")}))
    assert "destinatario" in refused and "550" not in refused


def test_a_prefix_is_not_repeated_by_the_unexpected_text() -> None:
    from searchjob.core.errors import described

    text = described("Errore imprevisto", KeyError("x"))
    assert text == "Errore imprevisto: riprova più tardi."
    assert described("Errore imprevisto", RuntimeError("Adzuna: chiave mancante")) == (
        "Errore imprevisto: Adzuna: chiave mancante")
