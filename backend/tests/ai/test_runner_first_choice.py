"""Finché la scelta iniziale manca, il Lettore di foto resta sul PC (spec Provider AI liberi §4.4, §6).

Il filtro sta nel runner (`run_role`, `first_model`, `vision_ready`): nessun chiamante passa un parametro. L'Estrattore
no: solo la lettura per sito era solo locale e la tiene `jobs.sources.extract_ai`; le sue altre letture usano il
cloud come prima (non regressione). Provider finti, nessun token.
"""

import shutil
import uuid
from datetime import UTC, datetime

import pytest

from searchjob.ai import roles as roles_mod
from searchjob.ai import runner
from searchjob.ai.models import RoleSetting
from searchjob.privacy.destination import Consent, Data
from tests.ai.test_runner import _conn, env  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider

JPEG = b"\xff\xd8jpeg-finto"
READ = ['{"testo": "Cercasi gommista"}'] * 5
PHOTO = "lettore_foto"


@pytest.fixture()
def photo(env, tmp_path):  # type: ignore[no-untyped-def]  # noqa: F811
    """Il Lettore di foto vero nella cartella dei ruoli del test."""
    for role in (PHOTO, "estrattore"):
        shutil.copytree(roles_mod.ROLES_DIR / role, tmp_path / role)
    return env


def _cloud(env):  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = FakeProvider(list(READ))
    return env["fakes"]["cloud"]


def _local(env):  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "locale", provider="ollama")
    env["fakes"]["locale"] = FakeProvider(list(READ), is_local=True)
    return env["fakes"]["locale"]


def _choose(env, role: str = PHOTO) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    env["db"].add(RoleSetting(role=role, chosen_at=datetime.now(UTC)))
    env["db"].commit()


def _poster(env, role: str = PHOTO):  # type: ignore[no-untyped-def]  # noqa: F811
    return runner.run_role(role, {"testo_ocr": "Cercasi"}, profile_id=env["profile"].id, session=env["db"],
                           images=[JPEG], data=Data.PUBLIC_IMAGE)


def test_without_the_choice_the_cloud_gets_nothing_in_a_mixed_chain(photo) -> None:  # type: ignore[no-untyped-def]
    cloud, local = _cloud(photo), _local(photo)
    assert _poster(photo) == {"testo": "Cercasi gommista"}
    assert cloud.calls == [] and len(local.calls) == 1


@pytest.mark.parametrize("row", ["assente", "senza_scelta"])
def test_without_the_choice_and_only_the_cloud_it_says_to_choose(photo, row) -> None:  # type: ignore[no-untyped-def]
    if row == "senza_scelta":  # `reserve.mark` crea la riga da solo: non è una scelta
        photo["db"].add(RoleSetting(role=PHOTO, reserve_model="qwen3-vl:8b"))
        photo["db"].commit()
    cloud = _cloud(photo)
    with pytest.raises(runner.AllModelsFailed, match="Impostazioni → AI"):
        _poster(photo)
    assert cloud.calls == []


def test_without_any_provider_the_message_is_the_usual_one(photo) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(runner.AllModelsFailed, match="Nessun provider AI collegato"):
        _poster(photo)


def test_after_the_choice_the_poster_goes_to_the_cloud(photo) -> None:  # type: ignore[no-untyped-def]
    _choose(photo)
    cloud = _cloud(photo)
    assert _poster(photo) == {"testo": "Cercasi gommista"}
    assert cloud.sent_images() == [JPEG]


def test_text_only_with_empty_ocr_sends_nothing(photo) -> None:  # type: ignore[no-untyped-def]
    _choose(photo)
    cloud = _cloud(photo)
    with pytest.raises(runner.AllModelsFailed, match="serve l'immagine"):
        runner.run_role(PHOTO, {"testo_ocr": " "}, profile_id=photo["profile"].id, session=photo["db"],
                        images=[JPEG], data=Data.PERSONAL_IMAGE)
    assert cloud.calls == []


def test_text_only_of_only_mrz_lines_sends_nothing(photo) -> None:  # type: ignore[no-untyped-def]
    _choose(photo)
    cloud, doc = _cloud(photo), uuid.uuid4()
    mrz = chr(10).join(("C<ITACA00000AA0<<<<<<<<<<<<<<<", "8001014M3001019ITA<<<<<<<<<<<0"))
    with pytest.raises(runner.AllModelsFailed, match="serve l'immagine"):
        runner.run_role(PHOTO, {"testo_ocr": mrz}, profile_id=photo["profile"].id, session=photo["db"],
                        images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc,
                        consents=(Consent("identita", doc),))
    assert cloud.calls == []


def test_text_only_photo_gets_the_text_only_procedure(photo) -> None:  # type: ignore[no-untyped-def]
    _choose(photo)
    cloud = _cloud(photo)
    runner.run_role(PHOTO, {"testo_ocr": "ATT3ST4T0 di Marco Bianchi"}, profile_id=photo["profile"].id, session=photo["db"],
                    images=[JPEG], data=Data.PERSONAL_IMAGE)
    assert cloud.sent_images() == [] and "Solo il testo dell'OCR" in cloud.calls[0]["system"]
    assert "Marco" not in cloud.sent_text()


def test_vision_ready_and_first_model_follow_the_choice(photo) -> None:  # type: ignore[no-untyped-def]
    pid, db = photo["profile"].id, photo["db"]
    _cloud(photo)
    assert not runner.vision_ready(db, PHOTO, pid, Data.PUBLIC_IMAGE)
    assert runner.first_model(db, PHOTO, pid) is None
    _choose(photo)
    assert runner.vision_ready(db, PHOTO, pid, Data.PUBLIC_IMAGE)
    first = runner.first_model(db, PHOTO, pid)
    assert first is not None and not first.local


def test_the_extractor_is_not_held_by_the_runner(photo) -> None:  # type: ignore[no-untyped-def]
    """Non regressione: le pagine delle fonti senza scelta per sito vanno al cloud come prima, anche senza scelta."""
    _conn(photo["db"], "cloud")
    photo["fakes"]["cloud"] = FakeProvider(['{"postings": []}'])
    out = runner.run_role("estrattore", {"url": "https://agenzia-finta.it", "testo": "Saldatore"},
                          profile_id=photo["profile"].id, session=photo["db"], data=Data.PUBLIC_TEXT)
    assert out == {"postings": []} and len(photo["fakes"]["cloud"].calls) == 1
    first = runner.first_model(photo["db"], "estrattore", photo["profile"].id)
    assert first is not None and not first.local


def test_first_local_model_skips_the_cloud(photo) -> None:  # type: ignore[no-untyped-def]
    pid, db = photo["profile"].id, photo["db"]
    _cloud(photo)
    assert runner.first_local_model(db, "estrattore", pid) is None
    _local(photo)
    first = runner.first_local_model(db, "estrattore", pid)
    assert first is not None and first.local
