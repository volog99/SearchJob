"""Stima del costo di un pulsante AI (lavori rimandati R2)."""

import pytest

from searchjob.ai.estimate import cost_text, estimate
from searchjob.ai.models import AiCall
from tests.ai.test_runner import _conn, env  # noqa: F401  (fixture condivisa)


@pytest.mark.parametrize(("eur", "text"), [
    (0.0004, "meno di 1 centesimo"), (0.012, "circa 1 centesimo"), (0.034, "circa 3 centesimi"),
    (0.153, "circa 0,15 €"), (1.5, "circa 1,50 €"),
])
def test_cost_text(eur: float, text: str) -> None:
    assert cost_text(eur) == text


def _user(e):  # type: ignore[no-untyped-def]
    return e["profile"].owner_id


def test_no_provider_says_ai_not_connected(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    e = estimate(env["db"], "prova", _user(env))
    assert (e.available, e.text) == (False, "AI non collegata")


def test_local_model_is_free(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "locale", provider="ollama")
    e = estimate(env["db"], "prova", _user(env))
    assert (e.local, e.eur, e.text) == (True, 0.0, "gratis, sul PC")


def test_history_average_times_calls(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    conn = _conn(env["db"], "cloud")
    for cost in (0.01, 0.02, 0.03):
        env["db"].add(AiCall(role="prova", model="claude-haiku-4-5", connection_id=conn.id, cost_eur=cost))
    env["db"].add(AiCall(role="prova", model="x", connection_id=conn.id, cost_eur=9.0, ok=False))  # fallita: esclusa
    env["db"].add(AiCall(role="altro", model="x", connection_id=conn.id, cost_eur=5.0))  # altro ruolo: escluso
    env["db"].commit()
    e = estimate(env["db"], "prova", _user(env), calls=2)
    assert e.eur == pytest.approx(0.04) and e.text == "circa 4 centesimi" and not e.local


def test_without_history_uses_catalog_price(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _conn(env["db"], "cloud")
    e = estimate(env["db"], "prova", _user(env))
    assert e.available and e.eur > 0 and e.text


def test_photo_reader_without_the_choice_is_estimated_on_the_pc(env, tmp_path) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """Il runner tiene il Lettore di foto sul PC finché manca la scelta: la stima segue la stessa catena."""
    import shutil
    from datetime import UTC, datetime

    from searchjob.ai import roles as roles_mod
    from searchjob.ai.models import RoleSetting

    shutil.copytree(roles_mod.ROLES_DIR / "lettore_foto", tmp_path / "lettore_foto")
    cloud = _conn(env["db"], "cloud")
    _conn(env["db"], "locale", provider="ollama")
    env["db"].add(RoleSetting(role="lettore_foto", mode="fisso", connection_id=cloud.id, model="claude-haiku-4-5"))
    env["db"].commit()
    e = estimate(env["db"], "lettore_foto", _user(env))
    assert (e.local, e.text, e.provider, e.choice_pending) == (True, "gratis, sul PC", "locale", True)
    setting = env["db"].get(RoleSetting, "lettore_foto")
    setting.chosen_at = datetime.now(UTC)
    env["db"].commit()
    e = estimate(env["db"], "lettore_foto", _user(env))
    assert not e.local and e.text != "gratis, sul PC" and (e.provider, e.model, e.choice_pending) == ("cloud", "claude-haiku-4-5", False)


def test_estimate_without_provider_names_nothing(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    e = estimate(env["db"], "prova", _user(env))
    assert (e.provider, e.model, e.choice_pending) == (None, None, False)


def _photo_reader_role(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import shutil

    from searchjob.ai import roles as roles_mod

    shutil.copytree(roles_mod.ROLES_DIR / "lettore_foto", tmp_path / "lettore_foto")


def test_photo_reader_with_only_the_cloud_and_no_choice_asks_to_choose(env, tmp_path) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """Solo un modello in cloud e nessuna scelta: non «AI non collegata» (c'è) ma l'invito a scegliere."""
    _photo_reader_role(tmp_path)
    _conn(env["db"], "cloud")
    e = estimate(env["db"], "lettore_foto", _user(env))
    assert (e.available, e.text, e.choice_pending) == (False, "Scegli con quale AI leggere le foto", True)


def test_photo_reader_without_any_provider_says_ai_not_connected(env, tmp_path) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _photo_reader_role(tmp_path)
    e = estimate(env["db"], "lettore_foto", _user(env))
    assert (e.available, e.text) == (False, "AI non collegata")


def test_estimate_route(client, superuser_token_headers) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core.config import settings

    url = f"{settings.API_V1_STR}/ai/estimate"
    ok = client.get(url, params={"role": "rafforza_cv", "calls": 2}, headers=superuser_token_headers)
    assert ok.status_code == 200 and ok.json()["text"]
    assert client.get(url, params={"role": "nessuno"}, headers=superuser_token_headers).status_code == 404
    assert client.get(url, params={"role": "../segreti"}, headers=superuser_token_headers).status_code == 422
