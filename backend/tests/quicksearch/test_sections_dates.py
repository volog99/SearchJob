"""Ctrl K ampliato (F48): sezioni con sinonimi, date in parole, profilo vuoto."""

import re
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.quicksearch import dates, sections
from searchjob.quicksearch.service import search_all

API = settings.API_V1_STR
TODAY = date(2026, 12, 6)  # domenica


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Sezioni {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_sections_found_by_synonym_ignoring_accents() -> None:
    assert any(s["id"] == "/settings/ai" for s in sections.find("chiave api"))
    assert any(s["id"] == "/settings/sicurezza" for s in sections.find("PASSWORD cassaforte"))
    assert any(s["id"].startswith("/profilo") for s in sections.find("indirizzo di casa"))
    assert any(s["id"] == "/preferenze" for s in sections.find("stipendio"))


def test_sections_need_every_word_and_ignore_noise() -> None:
    assert sections.find("chiave elefante") == []
    assert sections.find("a") == []
    assert sections.find("") == []
    assert len(sections.find("impostazioni")) <= sections.LIMIT


def test_section_ids_are_real_settings_routes() -> None:
    ts = (Path(__file__).parents[3] / "frontend/src/components/Settings/settingsSectionList.ts").read_text(encoding="utf-8")
    real = set(re.findall(r'\|\s*"([a-z]+)"', ts)) | set(re.findall(r'id: "([a-z]+)"', ts))
    for s in sections.SECTIONS:
        if s["id"].startswith("/settings/"):
            assert s["id"].split("/")[2] in real, s["id"]


def test_date_words() -> None:
    f = lambda q: dates.parse(q, TODAY)  # noqa: E731
    assert f("ieri").start == date(2026, 12, 5)
    assert f("oggi").start == date(2026, 12, 6) and f("oggi").end == date(2026, 12, 6)
    assert f("l'altro ieri").start == date(2026, 12, 4)
    assert f("3 giorni fa").start == date(2026, 12, 3)
    d = f("3 dicembre")
    assert d is not None and d.start == d.end == date(2026, 12, 3)
    month = f("novembre")
    assert month is not None and (month.start, month.end) == (date(2026, 11, 1), date(2026, 11, 30))
    week = f("questa settimana")
    assert week is not None and (week.start, week.end) == (date(2026, 11, 30), date(2026, 12, 6))
    last = f("settimana scorsa")
    assert last is not None and (last.start, last.end) == (date(2026, 11, 23), date(2026, 11, 29))
    assert f("venerdì").start == date(2026, 12, 4)  # l'ultimo venerdì già passato


def test_date_words_leave_the_rest_and_do_not_fire_on_plain_words() -> None:
    d = dates.parse("magazziniere ieri", TODAY)
    assert d is not None and d.rest == "magazziniere"
    assert dates.parse("magazziniere", TODAY) is None
    assert dates.parse("", TODAY) is None
    assert dates.parse("ieri sera", TODAY) is not None  # parola che non conosco resta nel resto
    assert dates.parse("Maggiore Srl", TODAY) is None  # «maggio» dentro un'altra parola: non è una data
    assert dates.parse("Lunedì Pizza", TODAY).rest == "pizza"  # type: ignore[union-attr]
    assert dates.parse("31 febbraio", TODAY) is None  # data che non esiste


def test_empty_profile_returns_empty_lists_with_new_keys(db: Session) -> None:
    p = _profile(db)
    out = search_all(db, p.id, "ieri", today=TODAY)
    assert out["jobs"] == [] and out["applications"] == [] and out["sections"] == []
    assert out["when"] == "ieri"


def test_date_in_words_finds_jobs_and_applications_of_that_day(db: Session) -> None:
    p = _profile(db)
    day = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
    job = Job(profile_id=p.id, created_at=day, data={"title": "Magazziniere di ieri", "company": "Ditta Finta"})
    old = Job(profile_id=p.id, created_at=datetime(2026, 11, 1, tzinfo=UTC), data={"title": "Magazziniere vecchio"})
    db.add(job)
    db.add(old)
    db.commit()
    db.add(Application(profile_id=p.id, job_id=job.id, status="inviata", sent_at=day))
    db.commit()
    out = search_all(db, p.id, "ieri", today=TODAY)
    assert [h["title"] for h in out["jobs"]] == ["Magazziniere di ieri"]
    assert [h["title"] for h in out["applications"]] == ["Magazziniere di ieri"]
    narrowed = search_all(db, p.id, "vecchio ieri", today=TODAY)
    assert narrowed["jobs"] == []


def test_api_returns_sections_and_keeps_old_shape(client: TestClient, db: Session,
                                                  superuser_token_headers: dict[str, str]) -> None:
    p = _profile(db)
    r = client.get(f"{API}/profiles/{p.id}/search", params={"q": "chiave api"}, headers=superuser_token_headers)
    body = r.json()
    assert r.status_code == 200 and body["jobs"] == [] and body["sections"][0]["id"] == "/settings/ai"
    assert body["applications"] == [] and body["when"] is None


def test_feb_29_falls_back_to_the_last_leap_year_that_has_it() -> None:
    assert dates._day(date(2026, 12, 6), 29, 2) is None  # nessun 29 febbraio nei due anni guardati
    assert dates._day(date(2025, 3, 1), 29, 2) == date(2024, 2, 29)  # 2025 non è bisestile: si passa al 2024


def test_date_search_with_words_is_not_cut_by_a_limit_before_the_text_filter(db: Session) -> None:
    p = _profile(db)
    day = datetime(2026, 12, 5, 10, tzinfo=UTC)
    for i in range(205):
        db.add(Job(profile_id=p.id, data={"title": f"Altro {i}"}, created_at=day))
    db.add(Job(profile_id=p.id, data={"title": "Magazziniere raro"}, created_at=day - timedelta(hours=1)))
    db.commit()
    out = search_all(db, p.id, "ieri magazziniere", today=TODAY)
    assert [j["title"] for j in out["jobs"]] == ["Magazziniere raro"]
