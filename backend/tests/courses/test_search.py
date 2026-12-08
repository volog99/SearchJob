"""Corsi gratuiti (spec Corsi gratuiti §2, §6, §7): query senza dati personali, etichette, scadenza, cache 30 giorni."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.courses import search
from searchjob.courses.models import CourseResult
from searchjob.jobs.geo import region_of
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles.models import Profile

NOW = datetime(2026, 11, 10, 9, 0, tzinfo=UTC)


class _Backend:
    def __init__(self, results: list[WebResult]) -> None:
        self.results, self.queries = results, []

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        self.queries.append(query)
        return self.results


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Corsi {uuid.uuid4().hex[:12]}",  # type: ignore[union-attr]
                sheet={"basics": {"name": "Mario Finto", "email": "mario@finto.it", "location": {"city": "Bergamo"}}})
    db.add(p)
    db.commit()
    return p


RESULTS = [
    WebResult(url="https://www.regione.lombardia.it/corso-haccp", title="Corso HACCP gratuito - Regione Lombardia",
              snippet="Corso finanziato GOL, iscrizioni entro il 15 dicembre 2026, online."),
    WebResult(url="https://www.indeed.com/corso", title="Corso HACCP", snippet="Portale vietato"),
    WebResult(url="https://www.academyprivata.it/haccp", title="Corso HACCP 49 €", snippet="Prezzo speciale"),
]


def test_query_has_gap_and_region_but_no_personal_data(db: Session, profile: Profile) -> None:
    backend = _Backend(RESULTS)
    search.search(db, profile, "HACCP", backend=backend, now=NOW)
    q = backend.queries[0]
    assert "HACCP" in q and "Lombardia" in q and "Mario" not in q and "finto.it" not in q
    assert region_of("Bergamo") == "Lombardia" and region_of("Modena") == "Emilia-Romagna"


def test_labels_deadline_banned_portals_and_order(db: Session, profile: Profile) -> None:
    out = search.search(db, profile, "HACCP", backend=_Backend(RESULTS), now=NOW)
    assert [r.url for r in out.items] == ["https://www.regione.lombardia.it/corso-haccp",
                                         "https://www.academyprivata.it/haccp"]  # indeed scartato, a pagamento in fondo
    first, paid = out.items
    assert first.free and first.deadline and first.deadline.isoformat() == "2026-12-15"
    assert not paid.free and first.provider == "regione.lombardia.it"


def test_cache_30_days(db: Session, profile: Profile) -> None:
    backend = _Backend(RESULTS)
    search.search(db, profile, "Muletto", backend=backend, now=NOW)
    search.search(db, profile, "muletto", backend=backend, now=NOW + timedelta(days=29))
    assert len(backend.queries) == 2  # gratuiti e ampia, una volta sola
    search.search(db, profile, "Muletto", backend=backend, now=NOW + timedelta(days=31))
    assert len(backend.queries) == 4
    assert db.exec(select(CourseResult).where(CourseResult.profile_id == profile.id)).first() is not None


def test_fallback_to_static_list_and_missing_town(db: Session, profile: Profile) -> None:
    out = search.search(db, profile, "Inglese", backend=_Backend([]), now=NOW)
    assert out.fallback and out.items and out.notice and "Lombardia" in out.notice
    profile.sheet = {}
    db.add(profile)
    db.commit()
    backend = _Backend([])
    out = search.search(db, profile, "Excel", backend=backend, now=NOW)
    assert "Italia" in backend.queries[0] and out.notice and "nazionale" in out.notice
