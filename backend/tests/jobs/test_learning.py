import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, select

from searchjob.jobs import esco
from searchjob.jobs.learning import (
    learned_adjustments,
    preference_suggestions,
    record_discard,
    recurring_gaps,
)
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.score import score_job
from searchjob.models import User
from searchjob.profiles.models import Profile


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name="Impara", preferences={"zone": "Bergamo", "radius_km": 80})
    db.add(p)
    db.commit()
    return p


def _match(db: Session, profile: Profile, gaps: list[str] | None = None, **data: object) -> JobMatch:
    job = Job(profile_id=profile.id, data=JobPosting(**data).model_dump())  # type: ignore[arg-type]
    db.add(job)
    db.commit()
    match = JobMatch(job_id=job.id, profile_id=profile.id, score=60, gaps=gaps or [])
    db.add(match)
    db.commit()
    return match


def _score(profile: Profile, posting: JobPosting) -> int:
    return score_job(profile, uuid.uuid4(), posting, ai_fit=70, pros=[], gaps=[], scam_flags=[]).score


def test_discard_reason_lowers_similar_scores(db: Session, profile: Profile) -> None:
    other = JobPosting(title="Venditore telefonico", company="Alfa S.r.l.", comune="Bergamo")
    before = _score(profile, other)
    record_discard(db, _match(db, profile, title="Venditore porta a porta", company="Beta"), "ruolo", None)
    record_discard(db, _match(db, profile, title="Magazziniere", company="Alfa Srl"), "azienda", "Mai più")
    adj = learned_adjustments(profile)
    assert adj["companies"]["alfa"] < 0 and adj["title_words"]["venditore"] < 0
    assert all(-10 <= v <= -2 for v in [*adj["companies"].values(), *adj["title_words"].values()])
    assert _score(profile, other) < before
    unrelated = JobPosting(title="Saldatore", company="Gamma", comune="Bergamo")
    assert _score(profile, unrelated) == _score(Profile(owner_id=profile.owner_id, name="x",
                                                        preferences=profile.preferences), unrelated)
    match = db.exec(select(JobMatch).where(JobMatch.discard_note == "Mai più")).one()
    assert match.status == "scartato" and match.discard_reason == "azienda" and match.discarded_at


def test_suggestion_after_three_distance_discards(db: Session, profile: Profile) -> None:
    for comune in ("Milano", "Brescia", "Cremona"):
        record_discard(db, _match(db, profile, title="Operaio", company="X", comune=comune), "troppo lontano", None)
    [suggestion] = [s for s in preference_suggestions(profile) if s.kind == "raggio"]
    assert suggestion.change["radius_km"] < 80 and "km" in suggestion.message
    assert profile.preferences["radius_km"] == 80  # mai applicata da sola
    assert learned_adjustments(profile)["distance"]["penalty"] <= -2


def test_salary_and_company_suggestions(db: Session, profile: Profile) -> None:
    for salary in (1000, 1100, 1150):
        record_discard(db, _match(db, profile, title="Commesso", company=f"Negozio {salary}", salary_max=salary,
                                  salary_unit="netto_mese"), "stipendio", None)
    for _ in range(2):
        record_discard(db, _match(db, profile, title="Autista", company="Trasporti Lenti Srl"), "azienda", None)
    kinds = {s.kind: s for s in preference_suggestions(profile)}
    assert kinds["stipendio"].change == {"salary_min": 1200.0}
    assert kinds["azienda"].change == {"companies_excluded_add": "Trasporti Lenti Srl"}


def test_recurring_gap_with_courses(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                    tmp_path: Path) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)  # senza ESCO: si raggruppa per testo
    esco.load_index.cache_clear()
    for i, gap in enumerate(("Manca: patentino muletto", "Patentino muletto", "patentino del muletto")):
        _match(db, profile, gaps=[gap, *(["Inglese B2"] if i < 2 else [])], title="Carrellista", company="Y")
    gaps = recurring_gaps(db, profile)
    muletto = next(g for g in gaps if "muletto" in g.skill)
    assert muletto.count == 3 and muletto.courses
    assert any("muletto" in c.name.lower() or "muletto" in c.url.lower() for c in muletto.courses)
    assert all(c.url.startswith("https://") for c in muletto.courses)
    assert not any("inglese" in g.skill for g in gaps)  # 2 sole occorrenze: sotto la soglia di 3


def test_no_data_no_suggestions_no_error(db: Session) -> None:
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name="Nulla")  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    assert preference_suggestions(empty) == [] and recurring_gaps(db, empty) == []
    assert learned_adjustments(empty) == {"distance": None, "salary": None, "title_words": {}, "companies": {}}


def test_discard_api_requires_known_reason(client, superuser_token_headers, db: Session) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core.config import settings

    api, h = settings.API_V1_STR, superuser_token_headers
    pid = client.post(f"{api}/profiles/", json={"name": f"ApiScarti {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    profile = db.get(Profile, uuid.UUID(pid))
    match = _match(db, profile, title="Operaio", company="Z")  # type: ignore[arg-type]
    url = f"{api}/jobs/{match.job_id}/status"
    assert client.post(url, json={"status": "scartato"}, headers=h).status_code == 422
    assert client.post(url, json={"status": "scartato", "reason": "boh"}, headers=h).status_code == 422
    ok = client.post(url, json={"status": "scartato", "reason": "azienda", "note": "lenti"}, headers=h).json()
    assert ok["discard_reason"] == "azienda" and ok["discard_note"] == "lenti"
    assert client.post(url, json={"status": "salvato"}, headers=h).json()["status"] == "salvato"
    assert client.get(f"{api}/profiles/{pid}/suggestions", headers=h).json() == []
    assert client.get(f"{api}/profiles/{pid}/gaps", headers=h).json() == []


@pytest.mark.parametrize(("gap", "short"), [
    ("manca la certificazione haccp richiesta come preferenziale", "certificazione haccp"),
    ("Manca: patentino muletto", "patentino muletto"),
    ("Mancano: Inglese B2 (preferibile)", "inglese b2"),
    ("non possiede la patente C, richiesta per le consegne", "patente c"),
    ("Esperienza di almeno tre anni nella gestione di un magazzino con più turni", None),
    ("", None),
    ("   ", None),
])
def test_gap_becomes_short_skill(gap: str, short: str | None, monkeypatch: pytest.MonkeyPatch,
                                 tmp_path: Path) -> None:
    from searchjob.jobs.learning import short_skill

    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)  # senza ESCO: solo il testo
    esco.load_index.cache_clear()
    assert short_skill(gap) == short


def test_recurring_gaps_show_short_skills_only(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                              tmp_path: Path) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)
    esco.load_index.cache_clear()
    long_gap = "Esperienza di almeno tre anni nella gestione di un magazzino con più turni"
    for gap in ("manca la certificazione haccp richiesta come preferenziale", "Certificazione HACCP",
                "manca la certificazione HACCP (gradita)"):
        _match(db, profile, gaps=[gap, long_gap], title="Cuoco", company="Z")
    skills = [g.skill for g in recurring_gaps(db, profile)]
    assert "certificazione haccp" in skills
    assert all(len(s.split()) <= 4 for s in skills)  # niente frasi intere
