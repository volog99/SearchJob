"""Allegati degli annunci dal dettaglio (spec JS e formati §6): si cercano su richiesta, si salvano solo quelli
trovati nella pagina, dopo il controllo del contenuto, cifrati e con categoria `annuncio`. Siti finti, nessuna rete."""

import uuid
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.api.routes import job_attachments
from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.documents.models import Document
from searchjob.jobs.models import Job
from searchjob.jobs.sources import jsonld
from tests.utils.docs import make_docx, make_pdf

API = settings.API_V1_STR
PAGE = """<html><head><meta charset="utf-8"></head><body><h1>Magazziniere</h1>
<a href="/bandi/bando.pdf">Bando completo</a> <a href="/bandi/domanda.docx">Domanda</a>
<a href="/bandi/macro.docx">Modulo</a> <a href="/vietato/riservato.pdf">Riservato</a>
<a href="/setup.exe">Installa</a>
<a href="/archivio/2025/bando.pdf">Bando dell'anno scorso</a></body></html>"""


def _with_macro() -> bytes:
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(make_docx(["Modulo"]))) as z:
        members = {n: z.read(n) for n in z.namelist()}
    members["word/vbaProject.bin"] = b"\0" * 10
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, body in members.items():
            z.writestr(name, body)
    return buf.getvalue()


SITE: dict[str, tuple[bytes, str]] = {
    "/annuncio": (PAGE.encode(), "text/html; charset=utf-8"),
    "/bandi/bando.pdf": (make_pdf(["Bando di prova: patente B"]), "application/pdf"),
    "/bandi/domanda.docx": (make_docx(["Domanda di partecipazione"]), "application/octet-stream"),
    "/bandi/macro.docx": (_with_macro(), "application/octet-stream"),
    "/bando-diretto": (make_pdf(["Bando diretto"]), "application/pdf"),
    "/vietato/riservato.pdf": (make_pdf(["Riservato"]), "application/pdf"),
    "/robots.txt": (b"User-agent: *\nDisallow: /vietato/", "text/plain"),
}


@pytest.fixture()
def site(monkeypatch: pytest.MonkeyPatch, tmp_path) -> list[str]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    vault.reset()
    vault.setup("password-test")
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        body, ctype = SITE.get(request.url.path, (b"", "text/plain"))
        return httpx.Response(200 if request.url.path in SITE else 404, content=body,
                              headers={"content-type": ctype})

    monkeypatch.setattr(job_attachments, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    return seen


def _setup(client: TestClient, h: dict[str, str], db: Session, url: str | None) -> Callable[[str], str]:
    pid = client.post(f"{API}/profiles/", json={"name": f"Allegati {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), url=url, data={"title": "Magazziniere"}, status="pronto")
    db.add(job)
    db.commit()
    return lambda tail="": f"{API}/profiles/{pid}/jobs/{job.id}/attachments{tail}"


def test_search_then_save_one_attachment(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                         site: list[str]) -> None:
    h = normal_user_token_headers
    path = _setup(client, h, db, "https://ente-finto.it/annuncio")
    first = client.get(path(), headers=h).json()
    assert first == {"searched": False, "items": []} and site == []  # aprire il dettaglio non legge il sito
    found = client.post(path("/search"), headers=h).json()
    assert found["searched"] is True
    assert [(i["name"], i["label"], i["document_id"]) for i in found["items"]] == [
        ("bando.pdf", "Bando completo", None), ("domanda.docx", "Domanda", None), ("macro.docx", "Modulo", None),
        ("riservato.pdf", "Riservato", None), ("bando.pdf", "Bando dell'anno scorso", None)]
    pdf_url = found["items"][0]["url"]
    r = client.post(path("/save"), headers=h, json={"url": pdf_url})
    assert r.status_code == 200 and r.json()["document_id"]
    doc = db.get(Document, uuid.UUID(r.json()["document_id"]))
    assert doc is not None and (doc.category, doc.original_name, doc.encrypted) == ("annuncio", "bando.pdf", True)
    assert str(doc.job_id) == path().split("/jobs/")[1].split("/")[0]
    again = client.post(path("/save"), headers=h, json={"url": pdf_url})
    assert again.json()["document_id"] == r.json()["document_id"]
    assert site.count("/bandi/bando.pdf") == 1  # già salvato: il sito non si rilegge
    listed = client.get(path(), headers=h).json()["items"]
    assert [i["document_id"] is not None for i in listed] == [True, False, False, False, False]  # stesso nome, altro link
    research = client.post(path("/search"), headers=h).json()["items"]
    assert [i["document_id"] is not None for i in research] == [True, False, False, False, False]  # cercare di nuovo
    # l'annuncio riletto da una fonte riscrive `Job.data`: l'elenco va cercato di nuovo, il file salvato resta
    job = db.get(Job, doc.job_id)
    assert job is not None
    db.refresh(job)
    job.data = {"title": "Magazziniere"}
    db.add(job)
    db.commit()
    after = client.get(path(), headers=h).json()
    assert after == {"searched": False, "items": [{"url": None, "name": "bando.pdf", "label": None,
                                                  "document_id": r.json()["document_id"]}]}


def test_errors_stay_on_their_attachment(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                         site: list[str]) -> None:
    h = normal_user_token_headers
    path = _setup(client, h, db, "https://ente-finto.it/annuncio")
    items = {i["name"]: i["url"] for i in client.post(path("/search"), headers=h).json()["items"]}
    macro = client.post(path("/save"), headers=h, json={"url": items["macro.docx"]})
    assert macro.status_code == 422 and "macro" in macro.json()["detail"]
    robots = client.post(path("/save"), headers=h, json={"url": items["riservato.pdf"]})
    # robots.txt è solo informazione (decisione del capo, 06/12/2026): la lettura a mano non si ferma
    assert robots.status_code == 200 and "/vietato/riservato.pdf" in site
    other = client.post(path("/save"), headers=h, json={"url": "https://altro-sito.it/qualunque.pdf"})
    assert other.status_code == 422  # solo i link trovati nella pagina dell'annuncio
    ok = client.post(path("/save"), headers=h, json={"url": items["domanda.docx"]})
    assert ok.status_code == 200
    names = {d.original_name for d in db.exec(select(Document).where(Document.category == "annuncio")).all()}
    assert "macro.docx" not in names and "domanda.docx" in names
    for r in (macro, other):
        assert "Error" not in r.json()["detail"] and "Exception" not in r.json()["detail"]


def test_library_error_text_never_reaches_the_user(client: TestClient, normal_user_token_headers: dict[str, str],
                                                  db: Session, site: list[str],
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: object, **__: object) -> None:
        raise ValueError("label empty or too long (idna)")

    monkeypatch.setattr(job_attachments.manual, "fetch_response", broken)
    h = normal_user_token_headers
    r = client.post(_setup(client, h, db, "https://ente-finto.it/annuncio")("/search"), headers=h)
    assert r.status_code == 502 and "idna" not in r.json()["detail"]


def test_job_link_that_is_itself_a_pdf(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                       site: list[str]) -> None:
    h = normal_user_token_headers
    path = _setup(client, h, db, "https://ente-finto.it/bando-diretto")
    items = client.post(path("/search"), headers=h).json()["items"]
    assert [(i["url"], i["name"]) for i in items] == [("https://ente-finto.it/bando-diretto", "annuncio.pdf")]
    assert client.post(path("/save"), headers=h, json={"url": items[0]["url"]}).status_code == 200


def test_locked_vault_and_job_without_link(client: TestClient, normal_user_token_headers: dict[str, str],
                                           db: Session, site: list[str]) -> None:
    h = normal_user_token_headers
    path = _setup(client, h, db, None)
    assert client.post(path("/search"), headers=h).status_code == 422
    assert client.get(path(), headers=h).json() == {"searched": False, "items": []}
    path = _setup(client, h, db, "https://ente-finto.it/annuncio")
    url = client.post(path("/search"), headers=h).json()["items"][0]["url"]
    vault.lock()
    assert client.post(path("/save"), headers=h, json={"url": url}).status_code == 409
    assert "/bandi/bando.pdf" not in site  # cassaforte chiusa: niente download inutile


def test_other_users_job_is_not_found(client: TestClient, normal_user_token_headers: dict[str, str],
                                      superuser_token_headers: dict[str, str], db: Session, site: list[str]) -> None:
    path = _setup(client, superuser_token_headers, db, "https://ente-finto.it/annuncio")
    h = normal_user_token_headers
    assert client.get(path(), headers=h).status_code in (403, 404)
    assert client.post(path("/search"), headers=h).status_code in (403, 404)
    own = _setup(client, h, db, None)  # il proprio profilo con l'annuncio di un altro
    mixed = own().split("/jobs/")[0] + "/jobs/" + path().split("/jobs/")[1]
    assert client.get(mixed, headers=h).status_code == 404
    assert client.post(mixed + "/search", headers=h).status_code == 404
    assert site == []
