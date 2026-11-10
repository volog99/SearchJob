"""Nomi delle azioni e messaggi del registro: in italiano, senza segreti e senza parole mascherate per sbaglio."""

import pytest

from searchjob.actions.service import clean_message, endpoint_of, label_for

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
