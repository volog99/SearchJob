"""Annunci fantasma: età e ripubblicazioni (spec Annunci affidabili §3), senza token."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, select

from searchjob.jobs import freshness
from searchjob.jobs.dedup import upsert_jobs
from searchjob.jobs.models import JobPosting
from searchjob.jobs.score import score_job
from searchjob.jobs.sources.base import RawJob
from searchjob.jobs.staleness import staleness
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings

NOW = datetime(2026, 11, 9, tzinfo=UTC)


def _day(days_ago: int) -> str:
    return (NOW - timedelta(days=days_ago)).date().isoformat()


def test_age_and_reposts() -> None:
    cfg = AppSettings()
    old = staleness(_day(46), [], NOW, cfg)
    assert [(lbl["kind"], lbl["malus"]) for lbl in old] == [("fantasma", 10)]
    assert staleness(_day(10), [], NOW, cfg) == []
    reposted = staleness(_day(2), [_day(80), _day(40), _day(2)], NOW, cfg)
    assert [(lbl["kind"], lbl["malus"]) for lbl in reposted] == [("ripubblicato", 5)]
    assert staleness(_day(2), [_day(200), _day(150), _day(2)], NOW, cfg) == []  # fuori dai 90 giorni
    assert staleness(None, [], NOW, cfg) == []  # data assente: nessun malus
    assert staleness("non una data", [], NOW, cfg) == []
    custom = AppSettings(stale_days=30, stale_malus=20)
    assert staleness(_day(31), [], NOW, custom)[0]["malus"] == 20


def test_score_applies_malus(db: Session) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Fantasma")  # type: ignore[union-attr]
    fresh = JobPosting(title="Magazziniere", company="Acme", posted_at=_day(1))
    stale = JobPosting(title="Magazziniere", company="Acme", posted_at=_day(100))
    no_bonus = AppSettings(criteria_levels={"w.fresh": 0})  # il bonus «appena uscito» (R9) qui non c'entra
    a = score_job(profile, uuid.uuid4(), fresh, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW, cfg=no_bonus)
    b = score_job(profile, uuid.uuid4(), stale, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW, cfg=no_bonus)
    assert a.score - b.score == 10 and b.labels[0]["text"] == "Probabilmente non più attivo"
    c = score_job(profile, uuid.uuid4(), fresh, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW,
                  cfg=AppSettings(criteria_levels={"w.fresh": 2}))
    assert c.score - a.score == 4  # «Conta» per «Annuncio appena uscito»: 4 punti (di serie «Non conta»)


def test_repost_dates_collected_on_merge(db: Session) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"Ripubbl {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    for days in (80, 40, 2, 2):  # l'ultima è la stessa data: non conta due volte
        raw = RawJob(source_kind="prova", url="https://esempio.it/annuncio/42", title="Magazziniere",
                     company="Acme", description="Magazziniere turno giorno", posted_at=_day(days),
                     fetched_at=NOW)
        upsert_jobs(db, profile, [raw])
    data: Any = db.exec(select(Profile)).first() and None
    from searchjob.jobs.models import Job
    job = db.exec(select(Job).where(Job.profile_id == profile.id)).one()
    assert len(job.data["posted_dates"]) == 3 and data is None


def test_labels_refreshed_when_list_is_shown(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings
    from searchjob.jobs.models import Job, JobMatch
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Old {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    old = (datetime.now(UTC) - timedelta(days=90)).date().isoformat()
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "posted_at": old, "posted_dates": [old]})
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, labels=[]))  # valutato quando era nuovo
    db.commit()
    [row] = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/jobs", headers=superuser_token_headers).json()
    assert any(lbl["kind"] == "fantasma" for lbl in row["match"]["labels"]) and row["match"]["score"] < 80
    [again] = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/jobs", headers=superuser_token_headers).json()
    assert again["match"]["score"] == row["match"]["score"]  # il malus si applica una volta sola
    db.expire_all()
    stored = db.get(JobMatch, job.id)
    assert stored is not None and (stored.score, stored.labels) == (80, [])  # la GET non scrive (regole 68 e 110)
    # il job periodico (e la fine della ricerca) salvano le stesse etichette, una volta sola
    assert freshness.save_fresh_labels(db, p.id) == 1
    assert freshness.save_fresh_labels(db, p.id) == 0
    db.expire_all()
    stored = db.get(JobMatch, job.id)
    assert stored is not None and (stored.score, stored.labels) == (row["match"]["score"], row["match"]["labels"])
    [after] = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/jobs", headers=superuser_token_headers).json()
    assert after == row  # l'utente vede lo stesso elenco prima e dopo il salvataggio


def test_periodic_poll_saves_labels_hourly(db: Session, monkeypatch) -> None:  # noqa: ANN001
    from searchjob.core import tasks
    from searchjob.jobs.models import Job, JobMatch
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Poll {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "expires_at": "2099-12-31", "salary_min": 1200}, active=False)
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, labels=[]))
    db.commit()
    assert freshness.poll in tasks._PERIODIC
    monkeypatch.setattr(freshness, "_last_poll", 0.0)
    freshness.poll()
    db.expire_all()
    assert [lbl["kind"] for lbl in db.get(JobMatch, job.id).labels] == ["sparito"]  # type: ignore[union-attr]
    db.get(JobMatch, job.id).labels = []  # type: ignore[union-attr]
    db.commit()
    freshness.poll()  # entro l'ora non rilegge
    db.expire_all()
    assert db.get(JobMatch, job.id).labels == []  # type: ignore[union-attr]


def test_save_reads_the_score_just_rewritten_by_the_worker(db: Session) -> None:
    from searchjob.core.db import engine
    from searchjob.jobs.models import Job, JobMatch
    from searchjob.profiles.models import Profile
    from searchjob.settings.service import get_settings

    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Riscritto {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "expires_at": "2099-12-31", "salary_min": 1200}, active=False)
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, labels=[]))
    db.commit()
    held = db.get(JobMatch, job.id)  # copia tenuta dalla sessione della ricerca
    assert held is not None and held.score == 80
    with Session(engine) as worker:  # il worker rivaluta l'annuncio nel frattempo
        worker.get(JobMatch, job.id).score = 60  # type: ignore[union-attr]
        worker.commit()
    assert freshness.save_fresh_labels(db, p.id) == 1
    db.expire_all()
    assert db.get(JobMatch, job.id).score == 60 - get_settings(db).ghost_gone_malus  # type: ignore[union-attr]


def test_one_failing_profile_does_not_stop_the_others(db: Session, monkeypatch) -> None:  # noqa: ANN001
    from searchjob.jobs import sources
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Rotto {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    done: list[uuid.UUID] = []

    def flaky(session: Session, profile_id: uuid.UUID, *a: object) -> int:
        if profile_id == p.id:
            raise RuntimeError("database occupato")
        done.append(profile_id)
        return 0

    for module, name in ((freshness, "save_fresh_labels"), (sources, "ensure_default_sources")):
        done.clear()
        monkeypatch.setattr(module, name, flaky)
        monkeypatch.setattr(freshness, "_last_poll", 0.0)
        freshness.poll() if module is freshness else sources.ensure_defaults_for_all(db)
        assert len(done) == len(db.exec(select(Profile.id)).all()) - 1  # tutti gli altri profili


def test_search_end_saves_labels_and_never_fails_for_them(db: Session, monkeypatch) -> None:  # noqa: ANN001
    from searchjob.actions import service as actions
    from searchjob.jobs import search
    from searchjob.jobs.models import Job, JobMatch, SearchRun
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Fine ricerca {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "expires_at": "2099-12-31", "salary_min": 1200}, active=False)
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, labels=[]))
    db.commit()
    monkeypatch.setattr(search, "run_search", lambda s, profile: SearchRun(profile_id=profile.id, status="errore"))
    monkeypatch.setattr(actions, "expect_search", lambda *a, **k: None)
    assert search.run_search_task({"profile_id": str(p.id)})["status"] == "errore"
    db.expire_all()
    assert [lbl["kind"] for lbl in db.get(JobMatch, job.id).labels] == ["sparito"]  # type: ignore[union-attr]

    def broken(*a: object, **k: object) -> int:
        raise RuntimeError("database occupato")

    monkeypatch.setattr(freshness, "save_fresh_labels", broken)
    assert search.run_search_task({"profile_id": str(p.id)})["status"] == "errore"  # la ricerca non cade


def test_empty_profile_and_jobs_without_match_do_not_break(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                                            db: Session) -> None:
    from searchjob.core.config import settings
    from searchjob.jobs.models import Job
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}")  # niente preferenze né annunci
    db.add(p)
    db.commit()
    url = f"{settings.API_V1_STR}/profiles/{p.id}/jobs"
    assert client.get(url, headers=superuser_token_headers).json() == []
    assert freshness.save_fresh_labels(db, p.id) == 0
    db.add(Job(profile_id=p.id, data={}))  # annuncio non ancora valutato
    db.commit()
    [row] = client.get(url, headers=superuser_token_headers).json()
    assert row["match"] is None and freshness.save_fresh_labels(db, p.id) == 0


def test_get_settings_does_not_create_the_row() -> None:
    from sqlalchemy import create_engine
    from sqlmodel import func

    from searchjob.settings.service import get_settings

    engine = create_engine("sqlite://")
    AppSettings.__table__.create(engine)  # type: ignore[attr-defined]
    with Session(engine) as s:
        assert get_settings(s).stale_days == AppSettings().stale_days  # predefiniti senza la riga
        assert s.exec(select(func.count()).select_from(AppSettings)).one() == 0


# --- Segnali di annuncio fantasma validi in Italia (T8, spec 2026-11-11 §5.3) ---
from searchjob.jobs.staleness import ghost_signals, refresh_labels, same_text_cities  # noqa: E402


def test_ghost_signals_each_with_weight_and_explanation() -> None:
    cfg = AppSettings()
    labels = ghost_signals({"description": "x"}, active=False, source="extract_ai", cities=3, cfg=cfg)
    kinds = {lbl["kind"]: lbl for lbl in labels}
    assert set(kinds) == {"senza_scadenza", "senza_dati", "sparito", "piu_citta"}
    assert kinds["sparito"]["malus"] == cfg.ghost_gone_malus
    assert all(lbl["help"] for lbl in labels)  # spiegazione leggibile nel dettaglio


def test_ghost_signals_absent_on_a_healthy_posting() -> None:
    data = {"expires_at": "2026-12-31", "description": "x"}
    assert ghost_signals(data, active=True, source="jsonld", cities=1, cfg=AppSettings()) == []


def test_ghost_signals_empty_fields_do_not_break() -> None:
    assert ghost_signals({}, active=None, source=None, cities=0, cfg=AppSettings()) == [
        {"kind": "senza_scadenza", "text": "Senza data di scadenza", "malus": 2,
         "help": "Molti annunci veri indicano entro quando candidarsi; da solo non basta per dirlo fantasma."}]


def test_weight_zero_turns_a_signal_off() -> None:
    cfg = AppSettings(ghost_no_deadline_malus=0)
    assert ghost_signals({}, active=True, source="jsonld", cities=1, cfg=cfg) == []


def test_same_text_cities_counts_distinct_places() -> None:
    long = "Cerchiamo magazziniere con esperienza. " * 5
    jobs = [{"description": long, "location": "Bergamo"}, {"description": long, "location": "Milano"},
            {"description": long, "location": "Brescia"}, {"description": "altro", "location": "Roma"}]
    counts = same_text_cities(jobs)
    assert counts[0] == 3 and counts[3] == 0  # testo corto: nessun confronto
    assert same_text_cities([{}])[0] == 0  # senza testo nessun conteggio


def test_refresh_labels_applies_ghost_malus_once() -> None:
    class M:
        score, labels = 80, []

    m, cfg = M(), AppSettings()
    extra = {"active": False, "source": "jsonld", "cities": 1}
    assert refresh_labels(m, {"expires_at": "2026-12-31", "salary_min": 1200}, NOW, cfg, **extra) is True
    assert m.score == 80 - cfg.ghost_gone_malus
    assert refresh_labels(m, {"expires_at": "2026-12-31", "salary_min": 1200}, NOW, cfg, **extra) is False  # nessun doppio malus
    assert m.score == 80 - cfg.ghost_gone_malus


def test_quality_signals_by_level_and_false_positives() -> None:
    from searchjob.jobs.staleness import quality_signals

    cfg = AppSettings(reliability_levels={"a.nopay": 1, "a.vague": 1, "a.mail": 1})  # di serie sono «Non conta»
    kinds = lambda data, c=cfg: [s["kind"] for s in quality_signals(data, c)]  # noqa: E731
    assert kinds({"description": "x" * 300, "salary_min": 1000, "apply_email": "hr@azienda.it"}) == []
    assert kinds({"description": "x" * 300}) == ["senza_stipendio"]
    assert kinds({"description": "Corto"}, AppSettings()) == []  # di serie nessun segnale nuovo
    assert kinds({"salary_min": 1, "description": "Corto"}) == ["testo_vago"]
    assert kinds({"salary_min": 1, "apply_email": "mario.rossi@gmail.com"}) == ["email_personale"]
    assert kinds({"salary_min": 1, "apply_email": "hr@gmailcorp.it"}) == []  # dominio che comincia come uno personale
    off = AppSettings(reliability_levels={"a.nopay": 0})
    assert kinds({"description": "x" * 300}, off) == []  # «Non conta»
    assert kinds({}) == []  # niente dati: neutro
