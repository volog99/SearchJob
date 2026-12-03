"""Test ed E2E non escono mai in rete, anche con EURES e le fonti remote accese di serie (richiesta del 03/12/2026)."""

import socket

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.jobs import search
from searchjob.jobs.models import Source
from searchjob.jobs.sources import ensure_default_sources
from searchjob.models import User
from searchjob.profiles.models import Profile

REMOTE = ("eures", "jobicy", "himalayas", "weworkremotely", "hn_hiring")


def test_guard_blocks_and_records_real_requests(_no_real_network: list[str]) -> None:
    with httpx.Client() as client, pytest.raises(httpx.ConnectError, match="rete vera"):
        client.get("https://jobicy.com/api/v2/remote-jobs?geo=italy")
    assert _no_real_network == ["jobicy.com:443"]
    _no_real_network.clear()  # richiesta voluta: la guardia non deve far fallire questo test


def test_guard_lets_loopback_through(_no_real_network: list[str]) -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:  # server locale dei test: consentito
        socket.create_connection(server.getsockname(), timeout=2).close()
    assert _no_real_network == []


def test_sources_client_is_offline_in_tests(_no_real_network: list[str]) -> None:
    assert settings.SOURCES_ONLINE is False  # conftest e scripts/e2e.sh la spengono
    with search.sources_client() as client, pytest.raises(httpx.ConnectError, match="fonti spenta"):
        client.post("https://europa.eu/eures/eures-apps/searchengine/page/jv-search/search")
    assert _no_real_network == []


def test_search_with_default_sources_never_reaches_the_network(db: Session, _no_real_network: list[str]) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Fonti accese",
                      preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo", "radius_km": 30})
    db.add(profile)
    db.commit()
    by_kind = {s.kind: s for s in ensure_default_sources(db, profile.id)}
    assert all(by_kind[k].status == "attiva" for k in REMOTE)
    search.run_search(db, profile)
    for kind in REMOTE:  # lette davvero (accese), ma dal client finto: «errore», nessuna richiesta vera
        db.refresh(by_kind[kind])
        assert by_kind[kind].status == "errore", (kind, by_kind[kind].last_error)
    assert _no_real_network == []
    assert db.exec(select(Source).where(Source.profile_id == profile.id, Source.kind == "eures")).one().last_run_at is None
