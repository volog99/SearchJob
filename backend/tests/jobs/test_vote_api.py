"""R4: voto nell'API degli annunci, ordine «vicino a casa» (F9), limite d'età (F10), distribuzione dei voti (F7)."""

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.jobs.age_limit import age_limit_note
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.score import home_score
from searchjob.jobs.vote import vote_distribution, vote_from_score
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


@pytest.mark.parametrize("score,minutes,expected", [(80, None, 80), (80, 10, 80), (80, 15, 80), (80, 16, 79),
                                                    (80, 45, 50), (10, 90, 0), (None, 30, None)])
def test_home_score_loses_a_point_per_minute_over_fifteen(score: int | None, minutes: int | None,
                                                          expected: int | None) -> None:
    assert home_score(score, minutes) == expected


TODAY = date(2026, 12, 6)
CHECK = "Il testo indica un limite di {} anni: controlla il limite d'età indicato."


@pytest.mark.parametrize("text,birth,note", [
    ("Cerchiamo candidati, età massima 30 anni.", "1990-05-01", CHECK.format(30)),
    ("Massimo 35 anni, tempo pieno", "1999-01-01", None),  # 27 anni: sotto il limite, niente da dire
    ("Massimo 35 anni di età", None, CHECK.format(35)),
    ("fino a 28 anni di età", "", CHECK.format(28)),
    ("Richiesta esperienza di massimo 3 anni", "1990-05-01", None),  # falso positivo: non è l'età
    ("massimo 5 anni di esperienza nel ruolo", "1990-05-01", None),
    ("contratto di massimo 24 anni di servizio", "1990-05-01", None),
    ("", "1990-05-01", None), (None, None, None),
    ("età massima 30 anni", "non è una data", CHECK.format(30)),
])
def test_age_limit_note(text: str | None, birth: str | None, note: str | None) -> None:
    assert age_limit_note(text, birth, TODAY) == note


def test_age_limit_note_never_contains_the_users_age() -> None:
    """Privacy: la frase finisce nei «gaps» e viaggia con il resto; l'età di chi cerca non ci deve stare."""
    note = age_limit_note("età massima 30 anni", "1990-05-01", TODAY)
    assert note is not None and "36" not in note and "ne hai" not in note


def test_vote_distribution_counts_each_vote_and_survives_empty() -> None:
    assert vote_distribution([]) == [0] * 10
    assert vote_distribution([95, 94, 65, 64, 3, None]) == [2, 0, 0, 0, 0, 1, 1, 0, 1, 1]
    # indice 0 = voto 1: 3 e None sono voto 1; 64 è voto 6, 65 voto 7, 94 voto 9, 95 voto 10


def _profile_with_jobs(client: TestClient, h: dict[str, str], db: Session) -> str:
    pid = client.post(f"{API}/profiles/", json={"name": f"Voto {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    for title, score in (("Alto", 86), ("Medio", 65), ("Basso", 12)):
        job = Job(profile_id=uuid.UUID(pid), data=JobPosting(title=title, company="Ditta").model_dump())
        db.add(job)
        db.commit()
        db.add(JobMatch(job_id=job.id, profile_id=uuid.UUID(pid), score=score))
        db.commit()
    return pid


def test_jobs_list_carries_vote_and_home_score(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session) -> None:
    h = superuser_token_headers
    pid = _profile_with_jobs(client, h, db)
    rows = client.get(f"{API}/profiles/{pid}/jobs", headers=h).json()
    assert len(rows) == 3
    for r in rows:  # il punteggio può perdere qualche punto per l'età dell'annuncio: il voto segue quello mostrato
        assert r["vote"] == vote_from_score(r["match"]["score"]) and r["home_score"] == r["match"]["score"]
    assert [r["vote"] for r in rows] == sorted((r["vote"] for r in rows), reverse=True)


def test_jobs_list_without_a_match_has_no_vote(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Nudo {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    db.add(Job(profile_id=uuid.UUID(pid), data=JobPosting(title="Senza valutazione").model_dump()))
    db.commit()
    [row] = client.get(f"{API}/profiles/{pid}/jobs", headers=h).json()
    assert row["vote"] is None and row["home_score"] is None


def test_jobs_list_home_score_subtracts_minutes_over_fifteen(
        client: TestClient, superuser_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Con un tragitto finto di 45 minuti l'ordine «vicino a casa» perde 30 punti, il voto resta quello del punteggio."""
    from searchjob.api.routes import jobs as jobs_routes

    h = superuser_token_headers
    pid = _profile_with_jobs(client, h, db)
    monkeypatch.setattr(jobs_routes, "minutes_for", lambda _s, _p, postings: dict.fromkeys(postings, 45))
    rows = client.get(f"{API}/profiles/{pid}/jobs", headers=h).json()
    for r in rows:
        score = r["match"]["score"]
        assert r["commute_minutes"] == 45 and r["home_score"] == max(0, score - 30)
        assert r["vote"] == vote_from_score(score)


def test_insights_vote_distribution(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile_with_jobs(client, h, db)
    out = client.get(f"{API}/profiles/{pid}/insights", headers=h).json()
    assert out["vote_distribution"] == [1, 0, 0, 0, 0, 0, 1, 0, 1, 0]
    empty = client.post(f"{API}/profiles/", json={"name": f"Vuoto {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    assert client.get(f"{API}/profiles/{empty}/insights", headers=h).json()["vote_distribution"] == [0] * 10


def test_score_job_writes_the_age_note_in_gaps_without_changing_the_score(db: Session) -> None:
    from datetime import UTC, datetime

    from searchjob.jobs.score import score_job

    old = Profile(owner_id=uuid.uuid4(), name="Età", sheet={"basics": {"birthDate": "1960-01-01"}})
    empty = Profile(owner_id=uuid.uuid4(), name="Vuoto", sheet={})
    now = datetime(2026, 12, 6, tzinfo=UTC)
    text = JobPosting(title="Addetto", description="Età massima 30 anni.")
    plain = JobPosting(title="Addetto", description="Nessun limite.")
    a = score_job(old, uuid.uuid4(), text, ai_fit=60, pros=[], gaps=[], scam_flags=[], now=now)
    b = score_job(old, uuid.uuid4(), plain, ai_fit=60, pros=[], gaps=[], scam_flags=[], now=now)
    c = score_job(empty, uuid.uuid4(), text, ai_fit=60, pros=[], gaps=[], scam_flags=[], now=now)
    assert a.score == b.score and any("limite di 30 anni" in g for g in a.gaps)
    assert not any("ne hai" in g or "36" in g for g in a.gaps)  # privacy: l'età dell'utente non esce dai gaps
    assert not any("limite" in g for g in b.gaps)
    assert any("controlla il limite d'età" in g for g in c.gaps)  # profilo vuoto: non si rompe, si chiede di controllare
