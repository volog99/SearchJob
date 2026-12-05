"""Lettura delle foto sul PC (tappa D2): tempo massimo corto, pausa dopo un modello muto, avviso all'utente,
«thinking» spento su Ollama e il modello piccolo per primo (misure del 05/12/2026 su 8 GB di VRAM)."""

import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers import openai_compat
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.providers.openai_compat import (
    LOCAL_IMAGE_TIMEOUT,
    OpenAICompatProvider,
)
from searchjob.ai.roles import ROLES_DIR, load_role
from searchjob.documents import vision
from searchjob.notifications.models import Notification
from searchjob.privacy import Data
from searchjob.profiles.models import Profile
from tests.ai.test_provider_images import IMAGE_MSG, OPENAI_OK
from tests.documents.test_ingest import profile  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_png

TEXT_MSG = [{"role": "user", "content": "ciao"}]


@pytest.fixture(autouse=True)
def clean_pauses() -> Iterator[None]:
    openai_compat.silent_until.clear()
    yield
    openai_compat.silent_until.clear()


def _provider(seen: list[httpx.Request], *, name: str = "ollama", is_local: bool = True,
              fail: type[httpx.TransportError] | None = None) -> OpenAICompatProvider:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if fail:
            raise fail("finto", request=request)
        return httpx.Response(200, json=OPENAI_OK)

    client = httpx.Client(transport=httpx.MockTransport(handler), timeout=300)
    return OpenAICompatProvider("http://localhost:11434/v1", None, is_local=is_local, name=name, client=client)


@pytest.mark.parametrize(("name", "is_local", "messages", "timeout", "no_thinking"), [
    ("ollama", True, IMAGE_MSG, LOCAL_IMAGE_TIMEOUT, True),
    ("ollama", True, TEXT_MSG, 300, False),
    ("lmstudio", True, IMAGE_MSG, LOCAL_IMAGE_TIMEOUT, False),  # parametro di Ollama: agli altri non si manda
    ("openai", False, IMAGE_MSG, 300, False),
])
def test_only_local_images_get_the_short_wait(name: str, is_local: bool, messages: list[dict[str, Any]],
                                              timeout: float, no_thinking: bool) -> None:
    seen: list[httpx.Request] = []
    _provider(seen, name=name, is_local=is_local).complete(messages, model="m")
    assert seen[0].extensions["timeout"]["read"] == timeout
    assert (b'"reasoning_effort":"none"' in seen[0].content.replace(b" ", b"")) is no_thinking


def test_a_silent_model_is_not_tried_again_for_a_while(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(openai_compat.time, "monotonic", lambda: now[0])
    seen: list[httpx.Request] = []
    slow = _provider(seen, fail=httpx.ReadTimeout)
    with pytest.raises(ProviderError) as first:
        slow.complete(IMAGE_MSG, model="muto")
    assert first.value.kind == "timeout" and "il modello sul PC non risponde" in str(first.value)
    with pytest.raises(ProviderError) as again:
        slow.complete(IMAGE_MSG, model="muto")
    assert len(seen) == 1 and again.value.kind == "unavailable" and "non risponde" in str(again.value)

    ok = _provider(seen)
    ok.complete(TEXT_MSG, model="muto")  # il testo dello stesso modello e un altro modello non aspettano
    ok.complete(IMAGE_MSG, model="altro")
    assert len(seen) == 3
    now[0] += openai_compat.SILENT_PAUSE + 1
    ok.complete(IMAGE_MSG, model="muto")
    assert len(seen) == 4


def test_a_switched_off_server_starts_no_pause() -> None:
    seen: list[httpx.Request] = []
    for _ in range(2):
        with pytest.raises(ProviderError) as exc:
            _provider(seen, fail=httpx.ConnectError).complete(IMAGE_MSG, model="m")
        assert exc.value.kind == "unavailable"
    assert len(seen) == 2 and not openai_compat.silent_until


def test_the_user_is_told_that_the_pc_model_does_not_answer(
        db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="ollama", label="locale"))
    db.commit()
    silent = ProviderError("timeout", "il modello sul PC non risponde")
    fake = FakeProvider([silent] * 5, is_local=True)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    try:
        assert vision.read_image(db, profile.id, make_png(), "", data=Data.PUBLIC_IMAGE) is None
        notes = db.exec(select(Notification).where(Notification.profile_id == profile.id)).all()
        assert [n.title for n in notes] == ["Il modello sul PC non risponde"]
    finally:
        for table in (AiCall, ProviderConnection):
            db.exec(delete(table))  # type: ignore[call-overload]
        db.commit()


def test_the_small_vision_model_comes_first_and_serves_only_the_photo_reader(db: Session) -> None:
    db.exec(delete(RoleSetting))  # type: ignore[call-overload]
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="ollama", label="locale"))
    db.commit()
    try:
        photo = runner.model_chain(db, load_role(vision.ROLE, ROLES_DIR), user_id=uuid.uuid4())
        seeing = [model for _, model in photo if (info := runner.model_info(model)) and info.vision]
        assert seeing == ["qwen3.5:4b", "qwen3-vl:8b"]  # i modelli senza visione il runner li salta
        other = runner.model_chain(db, load_role("analista_documenti", ROLES_DIR), user_id=uuid.uuid4())
        assert "qwen3.5:4b" not in [model for _, model in other]
    finally:
        db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
        db.commit()


@pytest.mark.parametrize(("max_tokens", "wait"), [(1000, 90), (4096, 90), (8192, 180), (16384, 240)])
def test_the_wait_grows_with_the_answer_asked_up_to_a_cap(max_tokens: int, wait: int) -> None:
    """Pagina fitta: dopo una risposta troncata il runner richiede il doppio dei token, e un modello che funziona
    non deve passare per muto."""
    seen: list[httpx.Request] = []
    _provider(seen).complete(IMAGE_MSG, model="m", max_tokens=max_tokens)
    assert seen[0].extensions["timeout"]["read"] == wait
    with pytest.raises(ProviderError) as exc:
        _provider(seen, fail=httpx.ReadTimeout).complete(IMAGE_MSG, model="m", max_tokens=max_tokens)
    assert f"oltre {wait} s" in str(exc.value)
