"""Il guardiano di `tests/jsonguard.py` riconosce l'errore 10 e non segnala le scritture giuste."""

import uuid
from collections.abc import Generator

import pytest
from sqlalchemy.orm.attributes import flag_modified
from sqlmodel import Session, create_engine

from searchjob.jobs.models import SearchRun
from tests import jsonguard


@pytest.fixture
def session() -> Generator[Session]:
    engine = create_engine("sqlite://")
    SearchRun.__table__.create(engine)  # type: ignore[attr-defined]
    with Session(engine) as s:
        yield s
    engine.dispose()


def _run(session: Session) -> SearchRun:
    run = SearchRun(profile_id=uuid.uuid4())
    session.add(run)
    session.commit()
    return run


def _taken() -> list[str]:
    found = list(jsonguard.lost)
    jsonguard.lost.clear()  # la fixture autouse non deve fallire per le perdite volute qui
    return found


def test_10_errors_accumulated_on_an_expired_object_are_reported(session: Session) -> None:
    run = _run(session)  # dopo il commit l'oggetto è scaduto
    run.errors.append("fonte non raggiungibile")
    session.commit()
    assert _taken() == ["SearchRun.errors"]
    session.refresh(run)
    assert run.errors == []  # perso davvero


def test_10_reassigning_the_same_list_is_still_lost(session: Session) -> None:
    run = _run(session)
    errors = run.errors
    errors.append("x")
    run.errors = errors
    run.collected = 1
    session.commit()
    assert _taken() == ["SearchRun.errors"]


def test_correct_writes_are_not_reported(session: Session) -> None:
    run = _run(session)
    run.errors = [*run.errors, "a"]
    session.flush()
    session.commit()
    run.errors.append("b")
    flag_modified(run, "errors")
    session.commit()
    fresh = SearchRun(profile_id=uuid.uuid4())
    session.add(fresh)
    fresh.errors.append("prima del primo salvataggio")
    session.commit()
    assert fresh.errors == ["prima del primo salvataggio"] and run.errors == ["a", "b"]
    assert _taken() == []
