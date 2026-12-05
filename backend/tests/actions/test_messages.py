"""Nomi delle azioni e messaggi del registro: in italiano, senza segreti e senza parole mascherate per sbaglio."""

import pytest

from searchjob.actions.service import (
    clean_log_line,
    clean_message,
    endpoint_of,
    label_for,
    without_exception_names,
)

UUID = "3f2b8c1e-1d2a-4b5c-9e8f-0a1b2c3d4e5f"


@pytest.mark.parametrize(("method", "path", "label"), [
    ("POST", f"http://localhost:8000/api/v1/agent-errors/{UUID}/apply", "Applica la regola proposta"),
    ("POST", f"/api/v1/agent-errors/{UUID}/apply", "Applica la regola proposta"),
    ("POST", f"/api/v1/dev-changes/{UUID}/apply", "Applica la modifica"),
    ("POST", f"/api/v1/profiles/{UUID}/jobs/{UUID}/apply", "Candidatura veloce"),
    ("PUT", "http://127.0.0.1:8000/api/v1/settings/app?x=1", "Salva impostazioni"),
])
def test_label_for_known_actions(method: str, path: str, label: str) -> None:
    assert label_for(method, path) == label


@pytest.mark.parametrize("path", ["http://localhost:8000/api/v1/sconosciuto/1", "https://x.test/qualcosa"])
def test_unknown_label_has_no_method_nor_host(path: str) -> None:
    label = label_for("POST", path)
    assert "http" not in label and "POST" not in label and "(" not in label


def test_endpoint_without_host() -> None:
    assert endpoint_of("post", f"http://localhost:8000/api/v1/agent-errors/{UUID}/apply") == \
        "POST /agent-errors/{id}/apply"


@pytest.mark.parametrize("text", [
    "Password errata", "Chiave API non valida", "Il token è scaduto: rifai l'accesso",
    "Inserisci la password della cassaforte",
])
def test_normal_sentences_stay_intact(text: str) -> None:
    assert clean_message(text) == text


@pytest.mark.parametrize(("text", "secret"), [
    ("password=Segreta123!", "Segreta123!"),
    ('{"password": "Segreta123!"}', "Segreta123!"),
    ("api_key: abcd1234efgh", "abcd1234efgh"),
    ("Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def", "eyJhbGciOiJIUzI1NiJ9"),
    ("chiave sk-ant-api03-AbCdEfGhIjKlMnOpQr rifiutata", "sk-ant-api03-AbCdEfGhIjKlMnOpQr"),
    ("token ghp_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789", "ghp_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"),
])
def test_real_secrets_are_masked(text: str, secret: str) -> None:
    out = clean_message(text) or ""
    assert secret not in out and "•••" in out


def test_validation_json_becomes_italian() -> None:
    raw = ('[{"type":"greater_than_equal","loc":["body","stale_days"],"msg":"Input should be greater than or '
           'equal to 1","input":0,"ctx":{"ge":1}}]')
    out = clean_message(raw) or ""
    assert "Input should" not in out and "{" not in out and "almeno 1" in out


def test_exception_name_becomes_a_sentence() -> None:
    out = clean_message("Ricerca web non riuscita (DDGSException)") or ""
    assert "DDGSException" not in out and out.startswith("Ricerca web non riuscita")
    out = clean_message("httpx.ConnectError: [Errno 11001] getaddrinfo failed") or ""
    assert "ConnectError" not in out


@pytest.mark.parametrize(("text", "secret"), [
    ("ConnectError: https://mario:Segreta123@imap.finto.it/inbox", "Segreta123"),
    ("ConnectError: https://mario:Segreta123@imap.finto.it/inbox", "mario"),
    ("HTTPStatusError: 401 per https://api.finta.it/v1/jobs?app_id=12&app_key=CHIAVEFINTA", "CHIAVEFINTA"),
    ("RuntimeError: rifiutato api_key=abcd1234efgh", "abcd1234efgh"),
    ("RuntimeError: mittente mario.rossi@esempio.it", "mario.rossi"),
])
def test_log_line_keeps_the_technical_text_without_secrets(text: str, secret: str) -> None:
    out = clean_log_line(text)
    assert secret not in out and out.split(":")[0] == text.split(":")[0]  # il nome dell'eccezione resta


def test_log_line_without_the_user_folder() -> None:
    from pathlib import Path

    for home in (str(Path.home()), Path.home().as_posix()):
        out = clean_log_line(f'  File "{home}/progetto/x.py", line 3, in invia')
        assert home not in out and "~/progetto/x.py" in out


@pytest.mark.parametrize("text", [  # falso positivo: indirizzi e frasi normali restano come sono
    "Gmail ha rifiutato la password (codice 535): crea una password per le app",
    "Apri https://esempio.it/pagina@sezione e riprova", "Il servizio Timeout Manager non risponde",
])
def test_ordinary_text_is_not_touched(text: str) -> None:
    assert without_exception_names(text) == text
    assert clean_log_line(text) == text


def test_ai_text_without_exception_names() -> None:
    assert without_exception_names("Risposta RuntimeError: smtp 535 (SMTPAuthenticationError).") == \
        "Risposta smtp 535."
    assert without_exception_names("Un httpx.ConnectError di rete") == "Un errore di rete"
