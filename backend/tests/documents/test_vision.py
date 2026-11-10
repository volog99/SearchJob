"""Foto lette male dall'OCR: le legge l'AI locale con visione, mai il cloud (spec Fase 11 §A.5)."""

import pytest
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.documents import ocr
from searchjob.documents.ingest import ingest_upload, run_extract
from searchjob.documents.models import Document
from searchjob.profiles.models import Profile
from tests.documents.test_ingest import profile  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_png

READ = '{"testo": "ATTESTATO conduzione carrelli elevatori, scadenza 05/2026"}'


@pytest.fixture()
def fakes(db: Session, monkeypatch: pytest.MonkeyPatch) -> dict[str, FakeProvider]:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    out = {"cloud": FakeProvider([READ] * 3), "locale": FakeProvider([READ] * 3, is_local=True)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: out[conn.label])
    return out


def _local(db: Session) -> None:
    db.add(ProviderConnection(kind="api", provider="ollama", label="locale"))
    db.commit()


def _extract(db: Session, profile: Profile) -> Document:  # noqa: F811
    doc = ingest_upload(db, profile, "foto.png", make_png())
    run_extract({"document_id": str(doc.id)})
    db.expire_all()
    return db.get(Document, doc.id)  # type: ignore[return-value]


def test_low_confidence_photo_read_by_local_ai(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(db)
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("ATT3ST4T0 c4rr", 41.0))
    doc = _extract(db, profile)
    assert doc.read_method == "ai_locale" and "carrelli elevatori" in (doc.text or "")
    assert doc.status == "testo_estratto" and fakes["cloud"].calls == []


def test_without_tesseract_local_ai_reads_the_photo(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(db)
    monkeypatch.setattr(ocr.shutil, "which", lambda _name: None)
    doc = _extract(db, profile)
    assert doc.status == "testo_estratto" and doc.read_method == "ai_locale"


def test_no_local_model_keeps_ocr_text_and_never_uses_cloud(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("Attestato carrelli", 41.0))
    doc = _extract(db, profile)
    assert doc.read_method == "ocr" and doc.text == "Attestato carrelli" and fakes["cloud"].calls == []


def test_good_ocr_does_not_call_ai(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(db)
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("Attestato carrelli elevatori", 88.0))
    doc = _extract(db, profile)
    assert doc.read_method == "ocr" and fakes["locale"].calls == []
