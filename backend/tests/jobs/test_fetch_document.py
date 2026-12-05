"""Annunci in PDF, Word, Excel e immagini (spec JS e formati §5): il tipo si decide dai primi byte e dal
`Content-Type`, il testo viene dai lettori dei documenti; locandine e scansioni si rileggono solo con l'AI sul PC."""

import io
import json
import uuid

import httpx
import pytest
from PIL import Image
from sqlmodel import Session, select

from searchjob import documents
from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.documents import fetched, ocr, vision
from searchjob.documents.readers import Extraction
from searchjob.jobs import manual
from searchjob.jobs.sources import jsonld
from searchjob.models import User
from searchjob.privacy import Data
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_docx, make_pdf, make_png

URL = "https://ente-finto.it/bando"


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))


def _client(body: bytes, content_type: str = "application/octet-stream") -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body, headers={"content-type": content_type})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_pdf_becomes_text_also_through_fetch_page() -> None:
    pdf = make_pdf(["Bando per Magazziniere a Bergamo"])
    assert "Magazziniere a Bergamo" in manual.fetch_document(URL, _client(pdf, "application/pdf"))
    assert "Magazziniere a Bergamo" in manual.fetch_page(URL, _client(pdf, "text/html"))  # la firma vince


def test_word_and_html_pages() -> None:
    assert manual.fetch_document(URL, _client(make_docx(["Cercasi cuoco"]))) == "Cercasi cuoco"
    html = "<html><body>Annuncio</body></html>"
    assert manual.fetch_document(URL, _client(html.encode(), "text/html; charset=utf-8")) == html


def test_executables_and_unreadable_formats_are_refused() -> None:
    with pytest.raises(ValueError, match="programma"):
        manual.fetch_document(URL, _client(b"MZ\x90\x00" + b"\0" * 80))
    assert manual.fetch_page(URL, _client(b"MZ\x90\x00" + b"\0" * 80)) == ""  # nel giro: pagina senza testo
    with pytest.raises(ValueError, match="non si legge"):
        documents.document_text(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 80, "application/vnd.ms-excel", URL)
    with pytest.raises(ValueError, match="non è un PDF"):
        documents.document_text(b"<html>errore</html>", "application/pdf", URL)


def test_long_pdf_is_refused_before_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fetched, "MAX_DOCUMENT_PAGES", 0)
    with pytest.raises(ValueError, match="troppo lungo"):
        documents.document_text(make_pdf(["x"]), "application/pdf", URL)


def _poster() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_poster_read_by_ocr_then_local_ai_when_ocr_is_poor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("C3rcas1 p1zza1olo", 40.0))
    seen: list[str] = []

    def read(image: bytes, ocr_text: str) -> str:
        seen.append(ocr_text)
        return "Cercasi pizzaiolo a Lecco"

    assert documents.document_text(_poster(), "image/png", URL) == "C3rcas1 p1zza1olo"
    assert documents.document_text(_poster(), "image/png", URL, read) == "Cercasi pizzaiolo a Lecco"
    assert seen == ["C3rcas1 p1zza1olo"]


def test_poster_without_tesseract_goes_to_local_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr.shutil, "which", lambda _name: None)
    assert documents.document_text(make_png(), "image/png", URL) == ""
    assert documents.document_text(make_png(), "image/png", URL, lambda image, text: "Autista C") == "Autista C"


def test_good_ocr_does_not_call_local_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("Cercasi barista", 90.0))
    assert documents.document_text(_poster(), "", URL, lambda image, text: pytest.fail("AI non necessaria")) \
        == "Cercasi barista"


def test_scanned_pdf_pages_read_by_local_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vision.readers_pdf, "render_page", lambda data, index: b"jpeg")
    extraction = Extraction("testo", None, "testo", pages=["testo", "", "x"], scanned=[1, 2, 3])
    pages: list[bytes] = []

    def read(image: bytes, ocr_text: str) -> str | None:
        pages.append(image)
        return "pagina letta" if not ocr_text else None

    assert vision.improve(b"%PDF", extraction, False, read) == "testo\n\npagina letta\n\nx"
    assert len(pages) == 2  # la pagina 3 non esiste: si salta
    assert vision.improve(b"%PDF", Extraction("solo testo", pages=["solo testo"]), False, read) == "solo testo"
    monkeypatch.setattr(vision, "MAX_SCAN_PAGES", 1)
    pages.clear()
    vision.improve(b"%PDF", extraction, False, read)
    assert len(pages) == 1


def test_scan_reader_only_with_local_vision(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[object] = []
    monkeypatch.setattr(vision, "available", lambda session, profile_id, data: asked.append(data) or False)
    assert vision.scan_reader(None, None) is None  # type: ignore[arg-type]
    assert asked == [Data.PUBLIC_IMAGE]  # locandine e scansioni degli annunci: immagini pubbliche
    calls: list[dict] = []
    monkeypatch.setattr(vision, "available", lambda session, profile_id, data: True)
    monkeypatch.setattr(vision, "read_image", lambda *args, **kw: calls.append(kw) or "ok")
    reader = vision.scan_reader(None, None)  # type: ignore[arg-type]
    assert reader is not None and reader(b"img", "ocr") == "ok" and calls


def test_scan_reader_calls_the_role_with_a_public_image(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict] = []

    def fake_run_role(role: str, payload: dict, **kwargs: object) -> dict:
        calls.append({"role": role, **kwargs})
        return {"testo": "Cercasi gommista"}

    monkeypatch.setattr(vision, "available", lambda session, profile_id, data: True)
    monkeypatch.setattr(runner, "run_role", fake_run_role)
    reader = vision.scan_reader(None, uuid.uuid4())  # type: ignore[arg-type]
    assert reader is not None and reader(make_png(), "") == "Cercasi gommista"
    assert calls[0]["role"] == vision.ROLE and calls[0]["data"] is Data.PUBLIC_IMAGE
    assert isinstance(calls[0]["images"], list) and len(calls[0]["images"]) == 1


@pytest.mark.parametrize(("data", "content_type"), [
    (b"%PDF-1.4\nnon un vero pdf", "application/pdf"),
    (b"\x89PNG\r\n\x1a\nrotta", "image/png"),
])
def test_reader_failures_become_a_fixed_italian_message(data: bytes, content_type: str) -> None:
    with pytest.raises(ValueError) as caught:
        documents.document_text(data, content_type, URL)
    assert str(caught.value) == fetched.UNREADABLE  # niente nome dell'eccezione nel messaggio (regola 165)


def test_import_manual_of_a_pdf_link_sends_clean_text(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"J3 {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    pdf = make_pdf(["Cercasi carrellista a Dalmine.", "Referente: Mario Rossi, hr@brembo-logistica.it"])
    monkeypatch.setattr(manual, "fetch_response", lambda url, *a, **kw: httpx.Response(
        200, content=pdf, headers={"content-type": "application/pdf"}, request=httpx.Request("GET", url)))
    answer = {"posting": {"title": "Carrellista"}, "fit": 60, "pros": [], "gaps": [], "scam_flags": []}
    fake = FakeProvider([json.dumps(answer)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    job, _ = manual.import_manual(db, profile, URL, None)
    sent = json.dumps(fake.calls)
    assert "carrellista a Dalmine" in sent and "Mario Rossi" not in sent
    assert "carrellista a Dalmine" in (job.raw_text or "")
    assert job.data["read_with"] == "documento"  # «Letto con» nell'esportazione (spec js-formati §6)


@pytest.mark.parametrize(("url", "text", "expected"), [(URL, None, "pagina"), (None, "Cercasi cuoco a Bergamo", None)])
def test_import_manual_says_how_it_was_read(db: Session, monkeypatch: pytest.MonkeyPatch, url: str | None,
                                           text: str | None, expected: str | None) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"J6 {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    html = b'<html><head><meta charset="utf-8"></head><body>Cercasi cuoco a Bergamo</body></html>'
    monkeypatch.setattr(manual, "fetch_response", lambda url, *a, **kw: httpx.Response(
        200, content=html, headers={"content-type": "text/html; charset=utf-8"}, request=httpx.Request("GET", url)))
    answer = {"posting": {"title": "Cuoco", "read_with": "documento"}, "fit": 60, "pros": [], "gaps": [],
              "scam_flags": []}  # il valore lo decide SearchJob, mai l'AI
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(answer)] * 3))
    job, _ = manual.import_manual(db, profile, url, text)
    assert job.data["read_with"] == expected


def test_read_with_never_goes_to_the_ai() -> None:
    from searchjob.jobs.clean import posting_for_ai

    assert "read_with" not in posting_for_ai({"title": "Cuoco", "read_with": "browser"})
