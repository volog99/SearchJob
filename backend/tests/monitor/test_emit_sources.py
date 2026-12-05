"""Lettura di una fonte nel monitor (`jobs/sources/__init__.py::fetch_source`): i cinque esiti, il nome ripulito,
e la fonte salvata come senza monitor."""

from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlmodel import Session, select

from searchjob import monitor
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source, register_adapter
from searchjob.jobs.sources.base import (
    RawJob,
    SourceDeferred,
    SourceNeedsSetup,
    SourcePaused,
)
from searchjob.models import User
from searchjob.monitor import bus
from searchjob.monitor.schemas import SourceEvent
from searchjob.profiles.models import Profile

KIND = "finta_monitor"
QUERY = SearchQuery(roles=["magazziniere"])


class _Adapter:
    kind = KIND

    def __init__(self) -> None:
        self.outcome: BaseException | int = 0

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return [RawJob(source_kind=KIND, external_id=f"x:{n}", title="Annuncio", fetched_at=datetime.now(UTC))
                for n in range(self.outcome)]


ADAPTER = _Adapter()


@pytest.fixture()
def source(db: Session) -> Generator[Source]:
    register_adapter(ADAPTER)  # type: ignore[arg-type]
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Fonti")
    db.add(profile)
    db.commit()
    item = Source(profile_id=profile.id, kind=KIND, name="Bacheca di prova", status="attiva")
    db.add(item)
    db.commit()
    monitor.clear()
    yield item
    monitor.clear()


def _rows() -> list[SourceEvent]:
    return [e.event for e in monitor.since(None)[1] if e.event.type == "fonte"]  # type: ignore[misc]


def _fetch(db: Session, source: Source, outcome: BaseException | int) -> list[RawJob]:
    ADAPTER.outcome = outcome
    return fetch_source(db, source, QUERY, httpx.Client())


def test_ok_with_the_number_of_jobs(db: Session, source: Source) -> None:
    assert len(_fetch(db, source, 3)) == 3
    start, end = _rows()
    assert (start.outcome, start.kind, start.name) == ("in_corso", KIND, "Bacheca di prova")
    assert (end.outcome, end.jobs, end.failure) == ("ok", 3, None) and end.seconds is not None


@pytest.mark.parametrize(("exc", "outcome", "status"), [
    (SourcePaused("ricetta vecchia"), "da_aggiornare", "da_aggiornare"),
    (SourceNeedsSetup("manca la chiave"), "da_configurare", "da_configurare"),
    (SourceDeferred(), "rimandata", "attiva"),
])
def test_paused_setup_and_deferred_are_not_errors(db: Session, source: Source, exc: BaseException, outcome: str,
                                                   status: str) -> None:
    assert _fetch(db, source, exc) == []
    end = _rows()[-1]
    assert end.outcome == outcome and end.failure is None and end.jobs is None
    assert source.status == status


def test_error_has_category_and_class_never_the_message(db: Session, source: Source) -> None:
    assert _fetch(db, source, httpx.ConnectError("rete-spia https://esempio.it/?q=mario")) == []
    end = _rows()[-1]
    assert end.outcome == "errore" and end.failure is not None
    assert (end.failure.category, end.failure.error_class) == ("rete", "ConnectError")
    assert source.status == "errore" and "rete-spia" not in str(monitor.since(None)[1])


@pytest.mark.parametrize(("name", "shown"), [
    ("", ""),
    ("https://www.portale.it/lavoro?q=mario.rossi@posta.it&tel=3331234567", "www.portale.it"),
    ("Annunci di mario.rossi@posta.it 333 123 4567", "Annunci di"),
])
def test_name_is_cleaned(db: Session, source: Source, name: str, shown: str) -> None:
    source.name = name
    _fetch(db, source, 1)
    assert {row.name for row in _rows()} == {shown}


def test_broken_monitor_never_changes_the_source(db: Session, source: Source,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_a: Any) -> None:
        raise RuntimeError("monitor rotto")

    monkeypatch.setattr(bus, "_append", broken)
    assert len(_fetch(db, source, 2)) == 2 and source.status == "attiva"
    assert _fetch(db, source, ValueError("guasto")) == [] and source.status == "errore"
