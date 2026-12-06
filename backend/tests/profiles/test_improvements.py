"""Suggerimenti del Profilo (F34): un elenco ordinato per peso, «Non mi interessa» per profilo, profilo vuoto."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.cv import quality
from searchjob.jobs import learning
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.models import User
from searchjob.profiles import Sheet, improvements
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session, sheet: dict | None = None) -> Profile:  # type: ignore[type-arg]
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Sugg {uuid.uuid4().hex[:12]}", sheet=sheet or {})
    db.add(p)
    db.commit()
    return p


def _build(db: Session, profile: Profile) -> list[improvements.Improvement]:
    """Come la rotta: lacune e controlli del CV calcolati fuori, il modulo li ordina e toglie quelli nascosti."""
    tips = quality.quality(Sheet.model_validate(profile.sheet or {}), None).suggestions
    return improvements.build(profile, learning.recurring_gaps(db, profile), tips)


def _gap(db: Session, profile: Profile, gap: str, times: int) -> None:
    for i in range(times):
        job = Job(profile_id=profile.id, data=JobPosting(title=f"Addetto {i}").model_dump())  # type: ignore[arg-type]
        db.add(job)
        db.commit()
        db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=50, gaps=[gap]))
        db.commit()


def test_via_route_empty_profile_and_dismiss(client: TestClient, superuser_token_headers: dict[str, str],
                                             normal_user_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Sugg API {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    res = client.get(f"{API}/profiles/{pid}/improvements", headers=h)
    assert res.status_code == 200
    items = res.json()  # profilo vuoto: non rompe, almeno dice che il CV è vuoto
    assert items  # senza questa riga la parte su dismiss e restore non girerebbe mai
    assert all(i["title"] and i["why"] for i in items)
    assert all("annunc" not in i["weight_text"] for i in items if i["kind"] == "cv")  # il CV non dipende dagli annunci
    first = items[0]["id"]
    assert client.post(f"{API}/profiles/{pid}/improvements/dismiss", json={"id": first}, headers=h).status_code == 200
    assert first not in [i["id"] for i in client.get(f"{API}/profiles/{pid}/improvements", headers=h).json()]
    assert client.post(f"{API}/profiles/{pid}/improvements/restore", json={"id": first}, headers=h).status_code == 200
    assert first in [i["id"] for i in client.get(f"{API}/profiles/{pid}/improvements", headers=h).json()]
    other = normal_user_token_headers
    assert client.get(f"{API}/profiles/{pid}/improvements", headers=other).status_code == 404
    assert client.post(f"{API}/profiles/{pid}/improvements/dismiss", json={"id": first}, headers=other).status_code == 404
    assert client.post(f"{API}/profiles/{pid}/improvements/restore", json={"id": first}, headers=other).status_code == 404
    # un id che non è tra i suggerimenti correnti non si scrive in `learned`
    bad = client.post(f"{API}/profiles/{pid}/improvements/dismiss", json={"id": "inventato"}, headers=h)
    assert bad.status_code == 422


def test_title_acronyms_are_case_insensitive_and_dismissed_list_is_capped(db: Session) -> None:
    assert improvements.title_of("Sap") == "SAP" and improvements.title_of("Patente c") == "Patente C"
    p = _profile(db)
    ids = [f"cv:x:{i}" for i in range(improvements.MAX_OFF + 20)]
    for i in ids:
        improvements.dismiss(db, p, i, known=ids)
    off = improvements.dismissed(p)
    assert len(off) == improvements.MAX_OFF and off[-1] == ids[-1]  # restano le più recenti


def test_recurring_gap_becomes_course_and_heaviest_first(db: Session) -> None:
    p = _profile(db)
    _gap(db, p, "SAP", 5)
    _gap(db, p, "Patente C", 3)
    out = _build(db, p)
    gaps = [i for i in out if i.kind in ("lacuna", "documento")]
    assert [g.title for g in gaps][:2] == ["SAP", "Patente C"]  # sigle e lettere singole in maiuscolo
    assert improvements.title_of("carrello elevatore") == "Carrello elevatore"
    assert gaps[0].weight == "alto" and gaps[0].action == "corsi"
    assert gaps[1].weight == "medio" and gaps[1].action == "carica"  # un documento si carica, non si «impara»
    order = ["alto", "medio", "basso", "nessuno"]
    assert [order.index(i.weight) for i in out] == sorted(order.index(i.weight) for i in out)


def test_cv_dates_do_not_change_score_and_dismiss_is_per_profile(db: Session) -> None:
    sheet = {"work": [{"name": "Acme", "position": "Autista", "startDate": "2021", "endDate": "2020"}]}
    a, b = _profile(db, sheet), _profile(db, sheet)
    dates = [i for i in _build(db, a) if i.kind == "cv"]
    assert dates and dates[0].weight == "nessuno" and dates[0].action == "scheda"
    known = [i.id for i in _build(db, a)]
    improvements.dismiss(db, a, dates[0].id, known=known)
    improvements.dismiss(db, a, dates[0].id, known=known)  # due volte: una sola voce
    assert dates[0].id not in [i.id for i in _build(db, a)]
    assert dates[0].id in [i.id for i in _build(db, b)]
    assert a.learned["suggestions_off"].count(dates[0].id) == 1
