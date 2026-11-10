"""Barra di avanzamento con i dettagli (spec Fase 9 §5b): i task scrivono fase e percentuale, l'API le restituisce."""

from sqlmodel import Session, select

from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def test_report_writes_progress_detail_and_steps(db: Session) -> None:
    seen: list[tuple[int, str | None]] = []

    def work(_payload: dict) -> dict:
        tasks.report(30, "Fonte 1 di 3: Indeed — 12 annunci")
        with Session(tasks._engine()) as s:  # visibile mentre il lavoro è in corso
            t = s.exec(select(tasks.Task).where(tasks.Task.kind == "prova.avanzamento")).all()[-1]
            seen.append((t.progress, t.detail))
        tasks.report(70, "Fonte 2 di 3: InfoJobs — 5 annunci")
        return {"ok": True}

    tasks.register("prova.avanzamento", work)
    task = tasks.submit("prova.avanzamento", {})
    tasks._execute(task.id)
    db.expire_all()
    done = db.get(tasks.Task, task.id)
    assert seen == [(30, "Fonte 1 di 3: Indeed — 12 annunci")]
    assert done.status == "done" and done.progress == 100  # type: ignore[union-attr]
    assert [s["detail"] for s in done.steps] == ["Fonte 1 di 3: Indeed — 12 annunci",  # type: ignore[union-attr]
                                                 "Fonte 2 di 3: InfoJobs — 5 annunci", "Fatto"]


def test_report_outside_a_task_is_harmless() -> None:
    tasks.report(50, "nessun task")  # chiamata fuori da un lavoro in background: non fa nulla


def test_active_tasks_for_the_activity_panel(client, superuser_token_headers, normal_user_token_headers,  # type: ignore[no-untyped-def]
                                             db: Session) -> None:
    owner = db.exec(select(User).where(User.is_superuser)).first()
    profile = Profile(owner_id=owner.id, name="Attività")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    task = tasks.submit("search.run", {"profile_id": str(profile.id)})
    rows = client.get(f"{API}/tasks/active", headers=superuser_token_headers).json()
    mine = [r for r in rows if r["id"] == str(task.id)]
    assert mine and mine[0]["label"] == "Ricerca annunci" and mine[0]["status"] == "queued"
    others = client.get(f"{API}/tasks/active", headers=normal_user_token_headers).json()
    assert all(r["id"] != str(task.id) for r in others)
    with Session(tasks._engine()) as s:  # niente esecuzione vera della ricerca nel test
        t = s.get(tasks.Task, task.id)
        s.delete(t)
        s.commit()


def test_search_reports_its_phases(db: Session) -> None:
    owner = db.exec(select(User).where(User.is_superuser)).first()
    profile = Profile(owner_id=owner.id, name="Fasi ricerca")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    task = tasks.submit("search.run", {"profile_id": str(profile.id)})
    tasks._execute(task.id)
    db.expire_all()
    details = [s["detail"] for s in db.get(tasks.Task, task.id).steps]  # type: ignore[union-attr]
    assert any(d.startswith("Raccolti 0 annunci") for d in details) and details[-1] == "Fatto"


def test_partial_scoring_failure_does_not_lock_the_progress(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import time

    from searchjob.ai.runner import AllModelsFailed
    from searchjob.jobs import search
    from searchjob.jobs.models import Job, JobMatch

    owner = db.exec(select(User).where(User.is_superuser)).first()
    profile = Profile(owner_id=owner.id, name="Valutazione a metà")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"}, status="in_analisi")
    db.add(job)
    db.commit()

    def half_scored(session, profile, jobs):  # type: ignore[no-untyped-def]
        match = session.merge(JobMatch(job_id=jobs[0].id, profile_id=profile.id, score=40))
        session.flush()  # scrittura aperta, come i lotti già valutati
        exc = AllModelsFailed(["AI non raggiungibile"])
        exc.partial = [match]  # type: ignore[attr-defined]
        raise exc

    monkeypatch.setattr(search, "score_batch", half_scored)
    task = tasks.submit("search.run", {"profile_id": str(profile.id)})
    start = time.monotonic()
    tasks._execute(task.id)
    assert time.monotonic() - start < 5  # senza il commit l'avanzamento aspettava 30 s il blocco di SQLite
    db.expire_all()
    details = [s["detail"] for s in db.get(tasks.Task, task.id).steps]  # type: ignore[union-attr]
    assert any(d.startswith("Valutati 1 annunci") for d in details)
