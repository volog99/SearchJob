"""Problemi minori rinviati della Fase 5: CV, moduli, export, preferenze."""

import uuid

from sqlmodel import Session, select

from searchjob.applications.forms.fields import FormField, classify
from searchjob.core.config import settings
from searchjob.cv.keywords import allowed_keywords
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

API = settings.API_V1_STR


def test_keyword_cap_zero_disables() -> None:
    sheet = Sheet.model_validate({"skills": [{"name": "Gestione magazzino"}, {"name": "Muletto"}]})
    assert allowed_keywords("Cerchiamo gestione magazzino e muletto", sheet, limit=0) == []


def test_past_salary_questions_are_current_salary() -> None:
    for label in ("Previous salary", "Last salary", "Salary history", "Retribuzione percepita", "Stipendio odierno",
                  "Present salary"):
        assert classify(FormField(ref="x", role="textbox", label=label)) == "ral_attuale", label


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"M5cv {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_export_skips_spontaneous_technical_jobs(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    db.add_all([Job(profile_id=p.id, source="spontanea", data={"title": "Candidatura spontanea", "company": "Segreta"}),
                Job(profile_id=p.id, data={"title": "Magazziniere", "company": "Visibile"})])
    db.commit()
    r = client.get(f"{API}/profiles/{p.id}/jobs/export", headers=superuser_token_headers, params={"fmt": "csv"})
    assert "Visibile" in r.text and "Segreta" not in r.text


def test_english_cv_without_ai_is_502(client, superuser_token_headers: dict[str, str], db: Session,  # noqa: ANN001
                                      monkeypatch) -> None:  # noqa: ANN001
    from searchjob.ai.runner import AllModelsFailed
    from searchjob.api.routes import cv as cv_route

    def no_ai(*a: object, **k: object) -> None:
        raise AllModelsFailed(["nessun provider"])

    monkeypatch.setattr(cv_route, "translate_sheet", no_ai)
    p = _profile(db)
    r = client.post(f"{API}/profiles/{p.id}/cv", headers=superuser_token_headers, json={"lang": "en"})
    assert r.status_code == 502 and "AI non disponibile" in r.text


def test_protected_preference_not_stored_in_clear() -> None:
    prefs = Preferences.model_validate({"protected_categories": True, "sfl_attivo": True})
    assert "protected_categories" not in prefs.model_dump()
