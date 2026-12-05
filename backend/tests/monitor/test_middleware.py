"""Errori del server nel monitor: middleware ASGI puro, modello della rotta (mai il percorso con i valori), classe
dell'errore (mai il messaggio); la risposta resta 500 e l'eccezione esce invariata."""

import asyncio
import uuid
from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from searchjob import monitor
from searchjob.api.routes import tasks as tasks_route
from searchjob.core.config import settings
from searchjob.main import app
from searchjob.monitor import MonitorErrors, bus
from searchjob.monitor.schemas import ServerErrorEvent

API = settings.API_V1_STR


@pytest.fixture(autouse=True)
def _empty() -> Generator[None]:
    monitor.clear()
    yield
    monitor.clear()


def _errors() -> list[ServerErrorEvent]:
    return [e.event for e in monitor.since(None)[1] if e.event.type == "errore_server"]  # type: ignore[misc]


def _boom(*_a: Any) -> None:
    raise RuntimeError("messaggio-spia mario.rossi@posta.it")


def test_error_of_a_route_with_a_parameter_has_the_model_never_the_value(
        monkeypatch: pytest.MonkeyPatch, superuser_token_headers: dict[str, str]) -> None:
    monkeypatch.setattr(tasks_route, "_visible_task", _boom)
    value = str(uuid.uuid4())
    r = TestClient(app, raise_server_exceptions=False).get(f"{API}/tasks/{value}", headers=superuser_token_headers)
    assert r.status_code == 500
    (event,) = _errors()
    assert (event.method, event.route) == ("GET", "/tasks/{task_id}")
    assert event.failure is not None and (event.failure.category, event.failure.error_class) == ("interno",
                                                                                                 "RuntimeError")
    dump = str(monitor.since(None)[1])
    assert value not in dump and "messaggio-spia" not in dump and "posta.it" not in dump


def test_the_exception_goes_out_unchanged(monkeypatch: pytest.MonkeyPatch,
                                          superuser_token_headers: dict[str, str]) -> None:
    monkeypatch.setattr(tasks_route, "_visible_task", _boom)
    with pytest.raises(RuntimeError, match="messaggio-spia"):
        TestClient(app).get(f"{API}/tasks/{uuid.uuid4()}", headers=superuser_token_headers)
    assert len(_errors()) == 1


def test_missing_route_and_handled_errors_are_not_server_errors(superuser_token_headers: dict[str, str]) -> None:
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get(f"{API}/contatti/mario", headers=superuser_token_headers).status_code == 404
    assert client.get(f"{API}/tasks/{uuid.uuid4()}", headers=superuser_token_headers).status_code == 404
    assert _errors() == []


def _scope(**extra: Any) -> dict[str, Any]:
    return {"type": "http", "method": "GET", "path": "/contatti/mario", "headers": [], **extra}


def _call(scope: dict[str, Any]) -> None:
    async def failing(_scope: Any, _receive: Any, _send: Any) -> None:
        raise LookupError("spia")

    async def nothing() -> dict[str, Any]:
        return {}

    async def ignore(_message: Any) -> None:
        return None

    with pytest.raises(LookupError, match="spia"):
        asyncio.run(MonitorErrors(failing)(scope, nothing, ignore))


class _Route:
    def __init__(self, path_format: Any) -> None:
        self.path_format = path_format


@pytest.mark.parametrize("scope", [
    _scope(),  # errore prima del routing: nessuna rotta
    _scope(route=object()),  # rotta senza modello
    _scope(route=_Route("/contatti/Mario Rossi")),  # modello che non regge lo schema
    _scope(route=_Route(None)),
], ids=["senza-rotta", "senza-modello", "modello-con-valori", "modello-vuoto"])
def test_without_a_valid_route_model_it_is_unknown_never_the_path(scope: dict[str, Any]) -> None:
    _call(scope)
    (event,) = _errors()
    assert event.route == "sconosciuta" and "mario" not in str(monitor.since(None)[1]).lower()


def test_route_that_fails_when_read_is_unknown_and_the_exception_is_the_same() -> None:
    class Strange:
        @property
        def path_format(self) -> str:
            raise RuntimeError("rotta strana")

    _call(_scope(route=Strange()))
    (event,) = _errors()
    assert event.route == "sconosciuta"


def test_unknown_method_is_other() -> None:
    _call(_scope(method="PROPFIND", route=_Route("/contatti/{contact_id}")))
    (event,) = _errors()
    assert (event.method, event.route) == ("ALTRO", "/contatti/{contact_id}")


def test_broken_monitor_still_gives_the_same_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_a: Any) -> None:
        raise RuntimeError("monitor rotto")

    monkeypatch.setattr(bus, "_append", broken)
    _call(_scope(route=_Route("/contatti/{contact_id}")))


def test_other_scopes_pass_through() -> None:
    seen: list[str] = []

    async def app_(scope: Any, _receive: Any, _send: Any) -> None:
        seen.append(scope["type"])
        raise LookupError("spia")

    with pytest.raises(LookupError):
        asyncio.run(MonitorErrors(app_)({"type": "lifespan"}, None, None))  # type: ignore[arg-type]
    assert seen == ["lifespan"] and _errors() == []


def test_the_app_has_the_middleware() -> None:
    assert any(m.cls is MonitorErrors for m in app.user_middleware)
