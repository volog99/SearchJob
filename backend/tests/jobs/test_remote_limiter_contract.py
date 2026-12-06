"""Contratto delle fonti da remoto: ogni richiesta passa prima dal limitatore (pausa comune e per sito). Rete finta."""

import httpx
import pytest

from searchjob.jobs.models import Source
from searchjob.jobs.sources import get_adapter, jsonld
from searchjob.jobs.sources.base import SearchQuery

REMOTE = ("himalayas", "remotive", "arbeitnow", "jobicy", "remoteok", "weworkremotely")


class _Spy(jsonld.DomainRateLimiter):
    def __init__(self, log: list[str]) -> None:
        super().__init__(0)
        self.log = log

    def wait(self, url: str) -> None:
        self.log.append(f"wait {httpx.URL(url).host}")


@pytest.mark.parametrize("kind", REMOTE)
def test_every_request_waits_for_the_limiter(kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    log: list[str] = []
    monkeypatch.setattr(jsonld, "limiter", _Spy(log))

    def handler(request: httpx.Request) -> httpx.Response:
        log.append(f"get {request.url.host}")
        return httpx.Response(200, json={})

    source = Source(profile_id=__import__("uuid").uuid4(), kind=kind, config={})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        try:
            get_adapter(kind).fetch(source, SearchQuery(roles=["cuoco", "barista"]), client=client)
        except Exception:  # noqa: BLE001 - risposta finta vuota: conta solo l'ordine delle richieste
            pass
    gets = [i for i, line in enumerate(log) if line.startswith("get ")]
    assert gets, kind
    for i in gets:
        assert i > 0 and log[i - 1] == log[i].replace("get ", "wait "), (kind, log)
