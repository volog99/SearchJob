"""Percorso reale d'invio di un documento d'identità al cloud dopo la conferma (difetto 1 della prova P5): ciò che
riceve il provider finto non ha cognome, nome, nascita, residenza, numero e codice fiscale della carta, con il profilo
vuoto e con il profilo di un'altra persona. Solo dati finti."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import delete

from searchjob.core import tasks
from searchjob.documents import consent
from searchjob.privacy import Consent
from tests.documents.test_identity_first import (  # noqa: F401  (fixture condivisa)
    API,
    _analyze,
    _doc,
    _fresh,
    _ocr,
    _photo,
    analyst,
    env,
)
from tests.privacy.test_identity_fields import CIE, SECRETS

SHEETS = [{}, {"basics": {"name": "Marco Bianchi"}}]  # profilo vuoto e profilo di un'altra persona


def _leaks(sent: str) -> list[str]:
    return [s for s in SECRETS if s in sent]


@pytest.mark.parametrize("sheet", SHEETS, ids=["profilo_vuoto", "altro_nome"])
def test_confirmed_identity_text_reaches_the_cloud_without_its_fields(env, sheet) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    env["profile"].sheet = sheet
    env["db"].add(env["profile"])
    env["db"].commit()
    doc = _doc(env, text=CIE, read_method="testo")
    env["fakes"]["cloud"].responses = [analyst(doc_type="Carta d'identità")]
    _analyze(env, doc, (Consent("identita", doc.id),))
    sent = env["fakes"]["cloud"].sent_text()
    assert sent and not _leaks(sent), sent
    assert "COGNOME / SURNAME" in sent and "<<" not in sent
    assert (doc.category, doc.text) == ("identita", None)


@pytest.mark.parametrize("sheet", SHEETS, ids=["profilo_vuoto", "altro_nome"])
def test_photo_of_the_card_read_and_analyzed_without_its_fields(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]  # noqa: F811
                                                                superuser_token_headers, sheet) -> None:
    """Foto letta male: il Lettore di foto riceve l'OCR e l'Analista il testo riletto, entrambi senza i campi."""
    env["profile"].sheet = sheet
    env["db"].add(env["profile"])
    env["db"].commit()
    _ocr(monkeypatch, CIE, 31.0)
    doc = _photo(env)
    assert doc.status == consent.PENDING and env["fakes"]["cloud"].calls == []
    env["db"].exec(delete(tasks.Task))
    env["db"].commit()
    env["fakes"]["cloud"].responses = [json.dumps({"testo": CIE}), analyst(doc_type="Carta d'identità")]
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers, json={"consent": ["identita"]})
    assert r.status_code == 200
    tasks.run_pending(ignore_schedule=True)
    cloud = env["fakes"]["cloud"]
    assert len(cloud.calls) == 2 and not _leaks(cloud.sent_text()), cloud.sent_text()
    assert _fresh(env, doc.id).category == "identita"
