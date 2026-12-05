"""Chiamate AI nel monitor (`ai/runner.py::run_role`): un passo per tentativo, salti con il motivo, e il risultato
di `run_role` e le righe di `ai_call` identici a prima. Provider finti, nessun token."""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob import monitor
from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import Completion, ProviderError, Usage
from searchjob.models import User
from searchjob.monitor import bus
from searchjob.monitor.schemas import AiEvent, AiSkipEvent, LinksEvent, MonitorEntry
from searchjob.privacy import Data
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLE_YAML = """
name: prova
description: ruolo di test
requirements: {category: estrazione}
max_tokens: 1000
output_schema:
  type: object
  required: [risposta]
  properties: {risposta: {type: string}}
"""
OK = '{"risposta": "ok"}'


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session) -> Generator[dict[str, Any]]:
    role_dir = tmp_path / "prova"
    role_dir.mkdir()
    (role_dir / "role.yaml").write_text(ROLE_YAML, encoding="utf-8")
    (role_dir / "system.md").write_text("Sei un assistente di test.", encoding="utf-8")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Marco", sheet={"basics": {"name": "Marco Bianchi"}})
    db.add(profile)
    db.commit()
    fakes: dict[str, FakeProvider] = {}

    def factory(conn: ProviderConnection) -> FakeProvider:
        if conn.label == "rotto":
            raise RuntimeError("chiave illeggibile")
        return fakes[conn.label]

    monkeypatch.setattr(runner, "provider_factory", factory)
    monitor.clear()
    yield {"profile": profile, "fakes": fakes, "db": db}
    monitor.clear()


def _conn(env: dict[str, Any], label: str, provider: str = "anthropic", budget: float | None = None,
          fake: FakeProvider | None = None) -> None:
    env["db"].add(ProviderConnection(kind="api", provider=provider, label=label, monthly_budget_eur=budget))
    env["db"].commit()
    if fake is not None:
        env["fakes"][label] = fake


def _run(env: dict[str, Any], **kw: Any) -> dict:
    return runner.run_role("prova", kw.pop("payload", {"testo": "ciao"}), profile_id=env["profile"].id,
                           session=env["db"], **kw)


def _ends() -> list[AiEvent]:
    return [e.event for e in monitor.since(None)[1] if e.event.type == "ai" and e.phase == "fine"]  # type: ignore[misc]


def _skips() -> list[AiSkipEvent]:
    return [e.event for e in monitor.since(None)[1] if e.event.type == "ai_salto"]  # type: ignore[misc]


def _entries() -> list[MonitorEntry]:
    return monitor.since(None)[1]


def test_successful_call_has_start_and_end_with_tokens(env: dict[str, Any]) -> None:
    _conn(env, "cloud", fake=FakeProvider([OK]))
    assert _run(env) == {"risposta": "ok"}
    rows = [e for e in _entries() if e.event.type == "ai"]
    assert [e.phase for e in rows] == ["inizio", "fine"] and rows[0].row_id == rows[1].row_id
    end = rows[1].event
    assert isinstance(end, AiEvent)
    assert (end.role, end.provider, end.local, end.attempt, end.reserve) == ("prova", "anthropic", False, 1, False)
    assert end.outcome == "ok" and end.failure is None and end.seconds is not None
    assert (end.input_tokens, end.output_tokens, end.cache_tokens) == (100, 50, 0)
    assert end.model  # il modello del catalogo, ripulito
    calls = env["db"].exec(select(AiCall)).all()
    assert [(c.ok, c.input_tokens, c.output_tokens) for c in calls] == [(True, 100, 50)]


@pytest.mark.parametrize(("kind", "category"), [
    ("auth", "chiave"), ("rate_limit", "limite"), ("unavailable", "non_disponibile"), ("bad_request", "interno"),
    ("timeout", "rete"),
])
def test_provider_error_has_its_category_never_the_message(env: dict[str, Any], kind: str, category: str) -> None:
    error = ProviderError(kind, "messaggio-spia-provider")  # type: ignore[arg-type]
    _conn(env, "cloud", fake=FakeProvider([error] * 10))  # ogni modello della catena
    with pytest.raises(runner.AllModelsFailed):
        _run(env)
    ends = _ends()
    assert ends and all(e.outcome == "errore" for e in ends)
    assert {(e.failure.category, e.failure.error_class) for e in ends if e.failure} == {(category, "ProviderError")}
    assert "messaggio-spia-provider" not in str([e.model_dump() for e in _entries()])
    assert [c.ok for c in env["db"].exec(select(AiCall)).all()] == [False] * len(ends)  # una riga per tentativo


def test_truncated_answer_then_a_new_attempt(env: dict[str, Any]) -> None:
    cut = Completion("{", Usage(10, 1000), "m", truncated=True)
    _conn(env, "cloud", fake=FakeProvider([cut, OK]))
    assert _run(env) == {"risposta": "ok"}
    first, second = _ends()
    assert first.outcome == "errore" and first.failure is not None and first.failure.category == "troncata"
    assert (first.attempt, second.attempt, second.outcome) == (1, 2, "ok")


def test_truncated_twice_raises_and_both_rows_close(env: dict[str, Any]) -> None:
    cut = Completion("{", Usage(10, 1000), "m", truncated=True)
    _conn(env, "cloud", fake=FakeProvider([cut, cut]))
    with pytest.raises(runner.ResponseTruncated):
        _run(env)
    ends = _ends()
    assert [e.failure.category for e in ends if e.failure] == ["troncata", "troncata"]
    assert len([e for e in _entries() if e.event.type == "ai" and e.phase == "inizio"]) == 2


def test_invalid_answer_then_a_valid_one(env: dict[str, Any]) -> None:
    _conn(env, "cloud", fake=FakeProvider(["non json spia-risposta", OK]))
    assert _run(env) == {"risposta": "ok"}
    first, second = _ends()
    assert first.failure is not None and first.failure.category == "risposta_non_valida"
    assert second.outcome == "ok" and second.attempt == 2
    assert "spia-risposta" not in str([e.model_dump() for e in _entries()])


def test_unexpected_exception_closes_the_row_and_goes_out_unchanged(env: dict[str, Any]) -> None:
    class Exploding(FakeProvider):
        def complete(self, *a: Any, **k: Any) -> Completion:
            raise KeyError("spia-inattesa")

    _conn(env, "cloud", fake=Exploding([]))
    with pytest.raises(KeyError, match="spia-inattesa"):
        _run(env)
    (end,) = _ends()
    assert end.outcome == "errore" and end.failure is not None
    assert (end.failure.category, end.failure.error_class) == ("interno", "KeyError")


def test_reserve_model_after_a_failure(env: dict[str, Any]) -> None:
    _conn(env, "primo", fake=FakeProvider([ProviderError("rate_limit")] * 10))
    _conn(env, "secondo", provider="openai", fake=FakeProvider([OK]))
    assert _run(env) == {"risposta": "ok"}
    ends = _ends()
    assert ends[0].reserve is False and ends[0].provider == "anthropic"
    assert (ends[-1].reserve, ends[-1].provider, ends[-1].outcome) == (True, "openai", "ok")


def test_budget_skip(env: dict[str, Any]) -> None:
    _conn(env, "caro", budget=0.0, fake=FakeProvider([OK]))
    _conn(env, "secondo", provider="openai", fake=FakeProvider([OK]))
    _run(env)
    assert list(dict.fromkeys(s.reason for s in _skips())) == ["budget"]


def test_provider_that_cannot_start_is_skipped(env: dict[str, Any]) -> None:
    _conn(env, "rotto")
    _conn(env, "secondo", provider="openai", fake=FakeProvider([OK]))
    _run(env)
    assert list(dict.fromkeys(s.reason for s in _skips())) == ["non_avviabile"]
    assert "chiave illeggibile" not in str([e.model_dump() for e in _entries()])


def test_privacy_and_consent_skips(env: dict[str, Any]) -> None:
    _conn(env, "cloud", fake=FakeProvider([OK, OK]))
    with pytest.raises(runner.AllModelsFailed):
        _run(env, data=Data.OBLIGATIONS)
    assert [e.event.reason for e in _entries() if e.event.type == "ai_non_usata"] == ["tutti_saltati"]
    with pytest.raises(runner.ConsentRequired):
        _run(env, data=Data.IDENTITY_TEXT)
    assert list(dict.fromkeys(s.reason for s in _skips())) == ["privacy", "conferma"]
    # serve solo la conferma dell'utente: non è un errore, nessuna riga «AI non usata» in più
    assert [e.event.reason for e in _entries() if e.event.type == "ai_non_usata"] == ["tutti_saltati"]
    assert env["fakes"]["cloud"].calls == []


def test_model_that_cannot_read_images_is_skipped(env: dict[str, Any]) -> None:
    _conn(env, "locale", provider="ollama", fake=FakeProvider([OK], is_local=True, accepts_images=False))
    with pytest.raises(runner.AllModelsFailed):
        _run(env, images=[b"img"], data=Data.PUBLIC_IMAGE)
    assert list(dict.fromkeys(s.reason for s in _skips())) == ["immagini"]


def _not_run() -> list[Any]:
    return [e.event for e in _entries() if e.event.type == "ai_non_usata"]


def test_no_model_at_all_leaves_one_row_with_the_reason(env: dict[str, Any]) -> None:
    with pytest.raises(runner.AllModelsFailed, match="Nessun provider AI collegato"):
        _run(env)
    (row,) = _not_run()
    assert (row.role, row.reason) == ("prova", "nessun_modello")


def test_chosen_key_removed_and_no_reserve(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "chosen_missing", lambda *a: True)
    with pytest.raises(runner.AllModelsFailed, match="non c'è più"):
        _run(env)
    assert [r.reason for r in _not_run()] == ["chiave_mancante"]


def test_only_cloud_models_when_the_pc_is_needed(env: dict[str, Any]) -> None:
    _conn(env, "cloud", fake=FakeProvider([OK]))
    with pytest.raises(runner.AllModelsFailed):
        _run(env, local_models_only=True)
    assert [r.reason for r in _not_run()] == ["serve_pc"]


def test_every_model_skipped_before_a_call(env: dict[str, Any]) -> None:
    _conn(env, "caro", budget=0.0, fake=FakeProvider([OK]))
    with pytest.raises(runner.AllModelsFailed):
        _run(env)
    assert [r.reason for r in _not_run()] == ["tutti_saltati"]
    assert env["fakes"]["caro"].calls == []


def test_a_failed_call_is_not_a_model_never_used(env: dict[str, Any]) -> None:
    _conn(env, "cloud", fake=FakeProvider([ProviderError("rate_limit")] * 10))
    with pytest.raises(runner.AllModelsFailed):
        _run(env)
    assert _not_run() == []  # la chiamata fallita ha già la sua riga d'errore


def test_a_skip_then_an_answer_is_not_a_model_never_used(env: dict[str, Any]) -> None:
    _conn(env, "caro", budget=0.0, fake=FakeProvider([OK]))
    _conn(env, "secondo", provider="openai", fake=FakeProvider([OK]))
    assert _run(env) == {"risposta": "ok"}
    assert _not_run() == []


def test_one_row_per_job_even_if_the_role_is_asked_many_times(env: dict[str, Any]) -> None:
    with monitor.activity(monitor.ActivityEvent(kind="lavoro", name="search.run")) as act:
        for _ in range(3):  # es. una chiamata per annuncio senza AI collegata
            with pytest.raises(runner.AllModelsFailed):
                _run(env)
    assert [(e.activity_id, e.event.type) for e in _entries() if e.event.type == "ai_non_usata"] == [
        (act.id, "ai_non_usata")]
    with pytest.raises(runner.AllModelsFailed):
        _run(env)  # fuori da un lavoro ogni richiesta ha la sua riga
    assert len(_not_run()) == 2


def test_local_call_is_marked_local(env: dict[str, Any]) -> None:
    _conn(env, "locale", provider="ollama", fake=FakeProvider([OK], is_local=True))
    _run(env)
    (end,) = _ends()
    assert end.local is True and end.provider == "ollama"


def test_ai_events_belong_to_the_running_activity(env: dict[str, Any]) -> None:
    _conn(env, "cloud", fake=FakeProvider([OK]))
    with monitor.activity(monitor.ActivityEvent(kind="lavoro", name="document.analyze")) as act:
        _run(env)
    assert {e.activity_id for e in _entries()} == {act.id}


def test_broken_monitor_never_changes_run_role(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_a: Any) -> None:
        raise RuntimeError("monitor rotto")

    monkeypatch.setattr(bus, "_append", broken)
    _conn(env, "caro", budget=0.0)
    _conn(env, "cloud", fake=FakeProvider([ProviderError("rate_limit"), OK]))
    _conn(env, "secondo", provider="openai", fake=FakeProvider([OK]))
    assert _run(env) == {"risposta": "ok"}
    assert [c.ok for c in env["db"].exec(select(AiCall)).all()] == [False, True]


def test_track_and_emit_with_a_bad_field_never_raise() -> None:
    monitor.clear()
    with monitor.track(AiEvent, role="Ruolo Con Spazi", provider="x", local=False) as row:
        row.update(outcome="ok")
    monitor.emit(AiSkipEvent, role="x", reason="motivo-inventato")
    monitor.emit(LinksEvent, checked=1, dead=0)
    assert [e.event.type for e in monitor.since(None)[1]] == ["link"]
    with pytest.raises(ValueError, match="dal lavoro"), monitor.track(AiEvent, role="", provider="", local=True):
        raise ValueError("dal lavoro")
