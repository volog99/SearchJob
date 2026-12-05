"""Il runner filtra la catena con la politica «dove può andare questo dato» (spec provider AI liberi §4.3).
Provider finti che registrano testo e immagini ricevuti: nessun token, nessuna rete, solo dati finti."""

import uuid

import pytest

from searchjob.ai import runner
from searchjob.ai.models import RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.privacy.destination import Consent, Data
from tests.ai.test_runner import _conn, env  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider

JPEG = b"\xff\xd8jpeg-finto"
MRZ = "C<ITACA00000AA0<<<<<<<<<<<<<<<\n8001014M3001019ITA<<<<<<<<<<<0\nBIANCHI<<MARCO<<<<<<<<<<<<<<<<"
IDENTITY_TEXT = f"CARTA DI IDENTITA\nCognome Bianchi nome Marco\n{MRZ}"
OK = ['{"risposta": "ok"}'] * 5


def _call(env, payload=None, **kw):  # type: ignore[no-untyped-def]  # noqa: F811
    return runner.run_role("prova", payload or {"testo": "Sono Marco Bianchi"}, profile_id=env["profile"].id,
                           session=env["db"], **kw)


def _cloud(env, fake=None):  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = fake or FakeProvider(list(OK))
    return env["fakes"]["cloud"]


def _local(env, fake=None):  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "locale", provider="ollama")
    env["fakes"]["locale"] = fake or FakeProvider(list(OK), is_local=True)
    return env["fakes"]["locale"]


# --- immagini senza `data`: errore prima di qualunque chiamata ---

@pytest.mark.parametrize("data", [None, Data.PERSONAL_TEXT, Data.PUBLIC_TEXT, Data.IDENTITY_TEXT])
def test_images_without_an_image_data_kind_are_refused(env, data) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, local = _cloud(env), _local(env)
    with pytest.raises(ValueError):
        _call(env, images=[JPEG], data=data)
    assert cloud.calls == [] and local.calls == []


def test_empty_images_count_as_no_images(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env)
    assert _call(env, images=[]) == {"risposta": "ok"}
    assert cloud.sent_images() == []


# --- testo di un documento d'identità ---

def test_identity_text_never_reaches_the_cloud_without_consent(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env)
    with pytest.raises(runner.ConsentRequired) as exc:
        _call(env, {"testo": IDENTITY_TEXT}, data=Data.IDENTITY_TEXT, document_id=uuid.uuid4())
    assert cloud.calls == []
    assert exc.value.ask == "identita" and exc.value.provider == "cloud"
    assert isinstance(exc.value, runner.AllModelsFailed)  # i chiamanti di oggi non si rompono
    assert "conferma" in str(exc.value) and "ConsentRequired" not in str(exc.value)


def test_identity_text_goes_to_the_local_model_in_a_mixed_chain(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, local = _cloud(env), _local(env)
    assert _call(env, {"testo": IDENTITY_TEXT}, data=Data.IDENTITY_TEXT) == {"risposta": "ok"}
    assert cloud.calls == [] and "BIANCHI<<MARCO" in local.sent_text()  # sul PC il testo resta intero


def test_local_down_and_cloud_without_consent_asks(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env)
    _local(env, FakeProvider([ProviderError("unavailable")] * 5, is_local=True))
    with pytest.raises(runner.ConsentRequired):
        _call(env, {"testo": IDENTITY_TEXT}, data=Data.IDENTITY_TEXT)
    assert cloud.calls == []


def test_identity_text_with_consent_goes_without_name_and_mrz(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, doc = _cloud(env), uuid.uuid4()
    out = _call(env, {"testo": IDENTITY_TEXT}, data=Data.IDENTITY_TEXT, document_id=doc,
                consents=(Consent("identita", doc),))
    assert out == {"risposta": "ok"}
    sent = cloud.sent_text()
    assert "Cognome" in sent  # il resto del testo parte
    assert "Bianchi" not in sent and "Marco" not in sent and "<<" not in sent


@pytest.mark.parametrize("doc_of_call", [None, "altro"])
def test_consent_of_another_document_is_ignored(env, doc_of_call) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env)
    document_id = uuid.uuid4() if doc_of_call else None
    with pytest.raises(runner.ConsentRequired):
        _call(env, {"testo": IDENTITY_TEXT}, data=Data.IDENTITY_TEXT, document_id=document_id,
              consents=(Consent("identita", uuid.uuid4()),))
    assert cloud.calls == []


# --- immagini ---

def test_personal_image_goes_to_the_cloud_as_text_only(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    skills = runner.ROLES_DIR / "prova" / "skills"
    skills.mkdir()
    (skills / "solo_testo.md").write_text("PROCEDURA SOLO TESTO", encoding="utf-8")
    cloud = _cloud(env)
    assert _call(env, {"testo_ocr": "Attestato di Marco Bianchi"}, images=[JPEG],
                 data=Data.PERSONAL_IMAGE) == {"risposta": "ok"}
    assert cloud.sent_images() == []
    assert "PROCEDURA SOLO TESTO" in cloud.sent_text() and "Bianchi" not in cloud.sent_text()


@pytest.mark.parametrize("kw", [{"consents": "immagine"}, {"remembered_image": True}])
def test_personal_image_with_consent_or_memory_sends_the_image(env, kw) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, doc = _cloud(env), uuid.uuid4()
    if "consents" in kw:
        kw = {"consents": (Consent("immagine", doc),)}
    _call(env, {"testo_ocr": "Attestato di Marco Bianchi"}, images=[JPEG], data=Data.PERSONAL_IMAGE,
          document_id=doc, **kw)
    assert cloud.sent_images() == [JPEG] and "Bianchi" not in cloud.sent_text()


def test_image_consent_of_another_document_sends_no_image(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, doc = _cloud(env), uuid.uuid4()
    _call(env, {"testo_ocr": "Attestato"}, images=[JPEG], data=Data.PERSONAL_IMAGE, document_id=doc,
          consents=(Consent("immagine", uuid.uuid4()),))
    assert cloud.calls and cloud.sent_images() == []


def test_remembered_image_needs_the_document(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env)  # «sempre per questo documento» senza dire quale documento: non vale
    _call(env, {"testo_ocr": "Attestato"}, images=[JPEG], data=Data.PERSONAL_IMAGE, remembered_image=True)
    assert cloud.calls and cloud.sent_images() == []


def test_identity_consent_works_with_a_model_without_vision(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, doc = _cloud(env, FakeProvider(list(OK), accepts_images=False)), uuid.uuid4()
    with pytest.raises(runner.ConsentRequired):  # la domanda ha senso: con «identita» parte il solo testo
        _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc)
    _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc,
          consents=(Consent("identita", doc),))
    assert len(cloud.calls) == 1 and cloud.sent_images() == [] and "<<" not in cloud.sent_text()


def test_identity_image_with_only_the_identity_consent_sends_text_only(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, doc = _cloud(env), uuid.uuid4()
    _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc,
          consents=(Consent("identita", doc),), remembered_image=True)
    assert cloud.sent_images() == [] and "<<" not in cloud.sent_text()


def test_identity_image_with_both_consents_sends_the_image(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, doc = _cloud(env), uuid.uuid4()
    _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc,
          consents=(Consent("identita", doc), Consent("immagine", doc)))
    assert cloud.sent_images() == [JPEG] and "<<" not in cloud.sent_text()


def test_public_image_goes_to_the_cloud_with_masked_text(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env)
    _call(env, {"testo_ocr": "Cercasi cuoco, scrivere a Marco Bianchi"}, images=[JPEG], data=Data.PUBLIC_IMAGE)
    assert cloud.sent_images() == [JPEG] and "Bianchi" not in cloud.sent_text()


def test_provider_that_refuses_images_is_skipped(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud = _cloud(env, FakeProvider(list(OK), accepts_images=False))
    with pytest.raises(runner.AllModelsFailed, match="immagini") as exc:
        _call(env, {"testo_ocr": "x"}, images=[JPEG], data=Data.PUBLIC_IMAGE)
    assert cloud.calls == [] and not isinstance(exc.value, runner.ConsentRequired)


def test_images_go_only_to_models_with_vision(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "ds", provider="deepseek")  # deepseek-flash con la visione, deepseek-v4-pro senza
    env["fakes"]["ds"] = fake = FakeProvider([ProviderError("unavailable")] * 5)
    with pytest.raises(runner.AllModelsFailed):
        _call(env, {"testo_ocr": "x"}, images=[JPEG], data=Data.PUBLIC_IMAGE)
    assert fake.calls and all(runner.model_info(c["model"]).vision for c in fake.calls)  # type: ignore[union-attr]


def test_text_only_works_with_a_model_without_vision(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "ds", provider="deepseek")
    env["db"].add(RoleSetting(role="prova", mode="fisso",
                              connection_id=env["db"].exec(__import__("sqlmodel").select(
                                  runner.ProviderConnection)).one().id, model="deepseek-v4-pro"))
    env["db"].commit()
    env["fakes"]["ds"] = fake = FakeProvider(list(OK))
    _call(env, {"testo_ocr": "x"}, images=[JPEG], data=Data.PERSONAL_IMAGE)
    assert fake.calls[0]["model"] == "deepseek-v4-pro" and fake.sent_images() == []


# --- obblighi e prudenza ---

def test_obligations_never_go_to_any_model(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    cloud, local = _cloud(env), _local(env)
    with pytest.raises(runner.AllModelsFailed):
        _call(env, {"testo": "obblighi"}, data=Data.OBLIGATIONS)
    assert cloud.calls == [] and local.calls == []


def test_local_connection_with_a_cloud_provider_is_treated_as_cloud(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    fake = _local(env, FakeProvider(list(OK), is_local=False))
    with pytest.raises(runner.ConsentRequired):
        _call(env, {"testo": IDENTITY_TEXT}, data=Data.IDENTITY_TEXT)
    assert fake.calls == []
    _call(env)  # testo personale: parte, ma pseudonimizzato
    assert "Bianchi" not in fake.sent_text()


def test_cloud_connection_with_a_local_adapter_is_still_masked(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    fake = _cloud(env, FakeProvider(list(OK), is_local=True))  # pseudonimizzazione: decide il lato prudente
    _call(env)
    assert fake.calls and "Bianchi" not in fake.sent_text()


def test_empty_profile_does_not_break_the_policy(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    env["profile"].sheet, env["profile"].name, env["profile"].contacts = {}, "", {}
    env["db"].add(env["profile"])
    env["db"].commit()
    cloud, doc = _cloud(env), uuid.uuid4()
    _call(env, {"testo": ""}, data=Data.IDENTITY_TEXT, document_id=doc, consents=(Consent("identita", doc),))
    _call(env, {"testo_ocr": "Attestato"}, images=[JPEG], data=Data.PERSONAL_IMAGE)
    assert len(cloud.calls) == 2 and cloud.sent_images() == []


# --- visione pronta ---

def test_vision_ready_follows_the_policy(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    pid = env["profile"].id
    assert not runner.vision_ready(env["db"], "prova", pid, Data.PUBLIC_IMAGE)  # nessun provider
    _cloud(env)
    assert runner.vision_ready(env["db"], "prova", pid, Data.PUBLIC_IMAGE)
    assert not runner.vision_ready(env["db"], "prova", pid, Data.PERSONAL_IMAGE)  # al cloud solo il testo
    assert not runner.vision_ready(env["db"], "prova", pid, Data.IDENTITY_IMAGE)
    _local(env)
    assert runner.vision_ready(env["db"], "prova", pid, Data.PERSONAL_IMAGE)
    assert runner.vision_ready(env["db"], "prova", pid, Data.IDENTITY_IMAGE)


def test_vision_ready_skips_providers_that_refuse_images(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _cloud(env, FakeProvider(list(OK), accepts_images=False))
    assert not runner.vision_ready(env["db"], "prova", env["profile"].id, Data.PUBLIC_IMAGE)


# --- chi ha letto: il chiamante lo sa senza indovinare (etichetta «Letto con…» dei documenti, P4) ---

def test_used_tells_who_answered_and_whether_the_image_left(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _cloud(env)
    used: dict = {}
    _call(env, {"testo_ocr": "Attestato"}, images=[JPEG], data=Data.PERSONAL_IMAGE, used=used)
    assert used == {"provider": "cloud", "local": False, "image": False}
    doc = uuid.uuid4()
    _call(env, {"testo_ocr": "Attestato"}, images=[JPEG], data=Data.PERSONAL_IMAGE, document_id=doc,
          consents=(Consent("immagine", doc),), used=used)
    assert used == {"provider": "cloud", "local": False, "image": True}


def test_used_names_the_local_model_in_a_mixed_chain(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(env)
    _cloud(env)
    used: dict = {}
    _call(env, {"testo_ocr": ""}, images=[JPEG], data=Data.IDENTITY_IMAGE, used=used)
    assert used == {"provider": "locale", "local": True, "image": True}
