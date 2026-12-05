"""Chiamate solo sui modelli del PC (`local_models_only`, ragione tecnica: finestre di NuExtract) e immagini."""

import pytest

from searchjob.ai import runner
from searchjob.privacy.destination import Data
from tests.ai.test_runner import _conn, env  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider


def _call(env, **kw):  # type: ignore[no-untyped-def]  # noqa: F811
    return runner.run_role("prova", {"testo": "x"}, profile_id=env["profile"].id, session=env["db"], **kw)


def test_local_models_only_never_calls_cloud(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "cloud")
    _conn(env["db"], "locale", provider="ollama")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "cloud"}'] * 5)
    env["fakes"]["locale"] = FakeProvider(['{"risposta": "locale"}'] * 5, is_local=True)
    assert _call(env, local_models_only=True) == {"risposta": "locale"}
    assert env["fakes"]["cloud"].calls == []


def test_local_models_only_without_local_model_fails(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "cloud"}'] * 5)
    with pytest.raises(runner.AllModelsFailed, match="sul PC"):
        _call(env, local_models_only=True)
    assert env["fakes"]["cloud"].calls == []


def test_images_go_only_to_local_vision_model(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "cloud")
    _conn(env["db"], "locale", provider="ollama")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "cloud"}'] * 5)
    env["fakes"]["locale"] = FakeProvider(['{"risposta": "letto"}'] * 5, is_local=True)
    assert _call(env, local_models_only=True, images=[b"\xff\xd8jpeg"], data=Data.PERSONAL_IMAGE) == {"risposta": "letto"}
    call = env["fakes"]["locale"].calls[0]
    assert runner.model_info(call["model"]).vision  # type: ignore[union-attr]
    parts = call["messages"][0]["content"]
    assert parts[0]["type"] == "text" and parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert env["fakes"]["cloud"].calls == []
