"""Lettore di foto con il provider scelto (spec Provider AI liberi §3, riga vision; §4.2).

Locandine e pagine scansionate degli annunci = immagine pubblica: dopo la scelta vanno anche al cloud, senza
conferma. Foto dei documenti dell'utente: finché `ingest` non riconosce l'identità prima di ogni invio (P4) si
leggono come «nel dubbio è identità», quindi mai al cloud senza conferma. Provider finti, nessun token.
"""

import uuid
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.documents import vision
from searchjob.documents.models import Document
from searchjob.privacy import Data
from searchjob.profiles.models import Profile
from tests.documents.test_ingest import profile  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_png

READ = '{"testo": "Cercasi gommista a Lodi"}'


@pytest.fixture()
def fakes(db: Session, monkeypatch: pytest.MonkeyPatch) -> dict[str, FakeProvider]:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    out = {"cloud": FakeProvider([READ] * 3), "locale": FakeProvider([READ] * 3, is_local=True)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: out[conn.label])
    yield out
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def _choose(db: Session) -> None:
    db.add(RoleSetting(role=vision.ROLE, chosen_at=datetime.now(UTC)))
    db.commit()


@pytest.mark.parametrize("ocr", ["Cercasi g0mmista", ""])
def test_after_the_choice_a_poster_goes_to_the_cloud_as_image(db: Session, profile: Profile, fakes, ocr) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _choose(db)
    reader = vision.scan_reader(db, profile.id)
    assert reader is not None and reader(make_png(), ocr) == "Cercasi gommista a Lodi"
    assert len(fakes["cloud"].sent_images()) == 1


def test_without_the_choice_posters_stay_on_the_pc(db: Session, profile: Profile, fakes) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    assert vision.scan_reader(db, profile.id) is None
    assert fakes["cloud"].calls == []


def test_document_photos_never_reach_the_cloud_without_consent(db: Session, profile: Profile, fakes) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """Anche dopo la scelta di un provider in cloud: una foto d'identità (o nel dubbio) chiede la conferma, nessuna
    chiamata; il ricordo «sempre per questo documento» non vale per l'identità."""
    _choose(db)
    doc = Document(profile_id=profile.id, original_name="foto.png", storage_path="x", sha256="0" * 64,
                   cloud_image_ok=True)
    assert not vision.available(db, profile.id, Data.IDENTITY_IMAGE)
    with pytest.raises(runner.ConsentRequired):
        vision.read_document(db, doc, make_png(), "C4RTA D1 1DENT1TA", data=Data.IDENTITY_IMAGE)
    assert fakes["cloud"].calls == []


def test_personal_photo_goes_to_the_cloud_as_text_and_says_so(db: Session, profile: Profile, fakes) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _choose(db)
    doc = Document(profile_id=profile.id, original_name="foto.png", storage_path="x", sha256="0" * 64)
    reading = vision.read_document(db, doc, make_png(), "Attestat0", data=Data.PERSONAL_IMAGE)
    assert reading == vision.Reading("Cercasi gommista a Lodi", "ai_testo") and fakes["cloud"].sent_images() == []
    doc.cloud_image_ok = True  # «Immagine, sempre per questo documento»
    reading = vision.read_document(db, doc, make_png(), "Attestat0", data=Data.PERSONAL_IMAGE)
    assert reading is not None and reading.method == "ai_immagine" and len(fakes["cloud"].sent_images()) == 1


def test_read_image_does_not_swallow_the_consent_request(db: Session, profile: Profile, fakes) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _choose(db)
    with pytest.raises(runner.ConsentRequired):
        vision.read_image(db, profile.id, make_png(), "", data=Data.IDENTITY_IMAGE, document_id=uuid.uuid4())
    assert fakes["cloud"].calls == []


def test_read_image_without_a_model_gives_none(db: Session, profile: Profile, fakes) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    assert vision.read_image(db, profile.id, make_png(), "", data=Data.PUBLIC_IMAGE) is None  # scelta mancante
