import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai.models import AiCall
from searchjob.applications.models import Application
from searchjob.dashboard.service import dashboard
from searchjob.jobs.models import Job, JobMatch, Source
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings

NOW = datetime(2026, 11, 9, 12, tzinfo=UTC)
FULL_SHEET = {"patenti": [{"categorie": ["B"]}], "work": [{"name": "X", "startDate": "2015-01", "endDate": "2024-01"}]}


@pytest.fixture(autouse=True)
def _keep_threshold(db: Session):  # type: ignore[no-untyped-def]
    """La soglia è globale: un test che la cambia la rimette com'era (sporcava test_search e le notifiche)."""
    before = {s.id: s.score_threshold for s in db.exec(select(AppSettings)).all()}
    yield
    db.rollback()
    for s in db.exec(select(AppSettings)).all():
        if s.id in before:
            s.score_threshold = before[s.id]
            db.add(s)
        else:
            db.delete(s)
    db.commit()


@pytest.fixture
def profile(db: Session) -> Profile:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Dash {uuid.uuid4().hex[:12]}", sheet=FULL_SHEET)
    db.add(p)
    db.commit()
    return p


def _job(db: Session, profile: Profile, *, days_ago: int, score: int, label: str = "magazziniere",
         reqs: list | None = None, none: bool = False, sent: bool = False, status: str = "nuovo") -> Job:
    created = NOW - timedelta(days=days_ago)
    job = Job(profile_id=profile.id, source="adzuna", created_at=created, occupation_label=label,
              requirements=reqs or [], no_requirements=none, data={"title": label.capitalize(), "company": "Ditta"})
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=score, status=status))
    if sent:
        db.add(Application(profile_id=profile.id, job_id=job.id, status="inviata", sent_at=created + timedelta(hours=1)))
    db.commit()
    return job


PATENTE_B = {"tipo": "patente", "valore": "B", "obbligatorio": True}
PATENTE_C = {"tipo": "patente", "valore": "C", "obbligatorio": True}


def test_counts_and_change_vs_previous_period(db: Session, profile: Profile) -> None:
    for d in (1, 2, 3):
        _job(db, profile, days_ago=d, score=80, sent=d == 1)
    _job(db, profile, days_ago=4, score=40)
    _job(db, profile, days_ago=10, score=90)  # periodo precedente (7 giorni)
    out = dashboard(db, profile, days=7, pertinent_only=False, now=NOW)
    assert out.totals.jobs.value == 4 and out.totals.jobs.change == 3  # 4 contro 1
    assert out.totals.pertinent.value == 3 and out.totals.applications.value == 1
    every = dashboard(db, profile, days=None, pertinent_only=False, now=NOW)
    assert every.totals.jobs.value == 5 and every.totals.jobs.change is None  # «tutto»: niente variazione
    assert len(out.trend) == 7 and sum(d.jobs for d in out.trend) == 4


def test_occupations_with_requirements_and_comparison(db: Session, profile: Profile) -> None:
    for _ in range(3):
        _job(db, profile, days_ago=1, score=80, label="magazziniere", reqs=[PATENTE_B])
    _job(db, profile, days_ago=1, score=50, label="magazziniere", reqs=[PATENTE_C])
    _job(db, profile, days_ago=1, score=85, label="cameriere", none=True)
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    [mag] = [o for o in out.occupations.with_requirements if o.label == "magazziniere"]
    assert mag.count == 4
    assert [(r.valore, r.pct, r.status) for r in mag.requirements] == [("B", 75, "ok"), ("C", 25, "missing")]
    assert [(o.label, o.count) for o in out.occupations.without_requirements] == [("cameriere", 1)]
    pertinent = dashboard(db, profile, days=30, pertinent_only=True, now=NOW)
    [mag] = [o for o in pertinent.occupations.with_requirements if o.label == "magazziniere"]
    assert mag.count == 3  # quello sotto soglia non conta


def test_empty_profile_unknown(db: Session, profile: Profile) -> None:
    profile.sheet = {}
    db.add(profile)
    db.commit()
    _job(db, profile, days_ago=1, score=80, reqs=[PATENTE_B])
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    assert out.occupations.with_requirements[0].requirements[0].status == "unknown"


def test_todo_top_jobs_and_system(db: Session, profile: Profile) -> None:
    db.exec(delete(AiCall))  # type: ignore[call-overload]
    db.add(AiCall(role="valutatore", model="m", input_tokens=1000, output_tokens=200, created_at=NOW - timedelta(days=2),
                  profile_id=profile.id))
    db.add(Source(profile_id=profile.id, kind="jsonld", name="Sito rotto", status="errore", config={"url": "https://x.it"}))
    db.commit()
    job = _job(db, profile, days_ago=1, score=95)
    _job(db, profile, days_ago=1, score=60)
    applied = _job(db, profile, days_ago=1, score=99)
    db.add(Application(profile_id=profile.id, job_id=applied.id, status="serve_intervento", reason="Manca la password"))
    db.commit()
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    assert any("Sito rotto" in t.text for t in out.todo) and any("intervento" in t.text.lower() for t in out.todo)
    assert out.top_jobs[0].job_id == job.id  # il migliore non ancora usato
    assert out.system.tokens_month == 1200


def test_todo_preview_waiting_for_send(db: Session, profile: Profile) -> None:
    """C0c: una candidatura in anteprima è «Da inviare» nelle cose da fare, con il collegamento alla candidatura."""
    job = _job(db, profile, days_ago=1, score=80)
    app = Application(profile_id=profile.id, job_id=job.id, status="anteprima")
    db.add(app)
    db.commit()
    todo = [t for t in dashboard(db, profile, days=30, pertinent_only=False, now=NOW).todo if t.kind == "da_inviare"]
    assert len(todo) == 1 and "«Conferma»" in todo[0].text and todo[0].link == f"/candidature?app={app.id}"


def test_todo_source_to_configure(db: Session, profile: Profile) -> None:
    db.add(Source(profile_id=profile.id, kind="jooble", name="Jooble", status="da_configurare",
                  last_error="Jooble: inserisci la chiave API"))
    db.commit()
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    [item] = [t for t in out.todo if "Jooble" in t.text]
    assert "da configurare" in item.text and "errore" not in item.text and item.link == "/settings/chiavi?servizio=jooble"


def test_todo_role_in_reserve_once_per_role(db: Session, profile: Profile) -> None:
    from searchjob.ai.models import RoleSetting

    db.add(RoleSetting(role="valutatore", reserve_model="claude-haiku-5-5", reserve_reason="Personale: credito finito",
                       reserve_since=NOW - timedelta(hours=2)))
    db.commit()
    try:
        out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
        assert [t for t in out.todo if t.kind == "riserva"] == []  # solo l'amministratore sceglie i modelli
        out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW, admin=True)
        [item] = [t for t in out.todo if t.kind == "riserva"]
        assert "Valutatore" in item.text and "claude-haiku-5-5" in item.text and "credito finito" in item.text
        assert "valutatore" not in item.text  # niente nomi tecnici
    finally:
        db.delete(db.get(RoleSetting, "valutatore"))
        db.commit()


def test_empty_database(db: Session, profile: Profile) -> None:
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    assert out.totals.jobs.value == 0 and out.todo == [] and out.top_jobs == []
    assert out.occupations.with_requirements == [] and out.funnel.inviate == 0


def test_api_and_ownership(client, superuser_token_headers: dict[str, str], normal_user_token_headers: dict[str, str],  # noqa: ANN001
                           db: Session) -> None:
    from searchjob.core.config import settings

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"ApiDash {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    url = f"{settings.API_V1_STR}/dashboard"
    r = client.get(url, headers=superuser_token_headers, params={"profile_id": str(p.id), "days": 7})
    assert r.status_code == 200 and r.json()["totals"]["jobs"]["value"] == 0
    assert isinstance(r.json()["keys"], list)  # l'amministratore vede il riquadro «Chiavi API»
    r = client.get(url, headers=normal_user_token_headers, params={"profile_id": str(p.id)})
    assert r.status_code == 404


def test_api_all_period(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"ApiAll {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    r = client.get(f"{settings.API_V1_STR}/dashboard", headers=superuser_token_headers,
                   params={"profile_id": str(p.id), "days": 0})
    assert r.status_code == 200 and r.json()["days"] is None and r.json()["totals"]["jobs"]["change"] is None


def test_only_preferred_requirements_count_as_without(db: Session, profile: Profile) -> None:
    preferred = {"tipo": "lingua", "valore": "inglese", "obbligatorio": False}
    _job(db, profile, days_ago=1, score=80, label="barista", reqs=[preferred], none=False)
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    assert [o.label for o in out.occupations.without_requirements] == ["barista"]
    assert out.occupations.with_requirements == []


def test_query_count_does_not_grow_with_jobs(db: Session, profile: Profile) -> None:
    from sqlalchemy import event

    from searchjob.core.db import engine

    for i in range(40):
        _job(db, profile, days_ago=1 + i % 20, score=80)
    queries: list[str] = []

    def count(*args) -> None:  # noqa: ANN002
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", count)
    try:
        out = dashboard(db, profile, days=3650, pertinent_only=False, now=NOW)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert out.totals.jobs.value == 40 and sum(d.jobs for d in out.trend) == 40
    assert len(queries) < 18  # fisse: +2 annunci in scadenza e loro impostazione (T1), +1 «risentirsi» (T15); uguali con 5 o 40 annunci


def test_errors_panel_agents_first_then_development(db: Session, profile: Profile,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.agent_errors import service as agent_errors
    from searchjob.agent_errors.devlog import DevError
    from searchjob.agent_errors.models import AgentError, RoleRule

    db.exec(delete(RoleRule))  # type: ignore[call-overload]
    db.exec(delete(AgentError))  # type: ignore[call-overload]
    db.commit()
    dev = [DevError(n, "medio", "Fase 1", f"errore {n}", f"regola {n}") for n in (3, 9, 5)]
    monkeypatch.setattr(agent_errors, "dev_errors", lambda: dev)
    assert [e.id for e in dashboard(db, profile, days=30, pertinent_only=False, now=NOW).errors] == ["9", "5", "3"]
    agent_errors.record(db, "copywriter", "bozza_non_fedele", "Lettera: numero inventato")
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW).errors
    assert [(e.source, e.role, e.severity) for e in out[:2]] == [("agenti", "copywriter", "grave"),
                                                                ("sviluppo", "Sviluppo", "medio")]
    assert out[0].solution is None and out[0].samples == ["Lettera: numero inventato"] and len(out) == 4
    error = db.exec(select(AgentError)).one()
    agent_errors.apply(db, error, "Cita solo i numeri presenti nel profilo.", created_by=None)
    assert dashboard(db, profile, days=30, pertinent_only=False, now=NOW).errors[0].solution == \
        "Cita solo i numeri presenti nel profilo."
    db.exec(delete(RoleRule))  # type: ignore[call-overload]
    monkeypatch.setattr(agent_errors, "dev_errors", lambda: [])
    db.exec(delete(AgentError))  # type: ignore[call-overload]
    db.commit()
    assert dashboard(db, profile, days=30, pertinent_only=False, now=NOW).errors == []


@pytest.fixture
def no_keys(db: Session):  # noqa: ANN201
    from searchjob.ai.models import ProviderConnection
    from searchjob.core.keys_models import KeyStatus, KeyUsage, ServiceKey

    def wipe() -> None:
        for table in (AiCall, ProviderConnection, ServiceKey, KeyStatus, KeyUsage):
            db.exec(delete(table))  # type: ignore[call-overload]
        db.commit()

    wipe()
    yield
    wipe()


def _key(db: Session, label: str, **kw: object):  # noqa: ANN202
    from searchjob.ai.models import ProviderConnection

    conn = ProviderConnection(kind="api", provider="anthropic", label=label, **kw)  # type: ignore[arg-type]
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return conn


def test_keys_panel_balance_and_month_tokens(db: Session, profile: Profile, no_keys: None) -> None:
    loaded = NOW - timedelta(days=3)
    conn = _key(db, "Personale", credit_loaded_eur=10.0, credit_loaded_at=loaded)
    _key(db, "Senza saldo")
    db.add(AiCall(role="r", model="m", connection_id=conn.id, input_tokens=1200, output_tokens=300,
                  cost_eur=2.0, created_at=NOW - timedelta(days=1)))
    db.add(AiCall(role="r", model="m", connection_id=conn.id, input_tokens=999, output_tokens=999,
                  created_at=NOW - timedelta(days=40)))  # mese scorso: non conta nei token del mese
    db.commit()
    out = dashboard(db, profile, days=30, pertinent_only=False, now=NOW, admin=True).keys
    assert out is not None and [k.label for k in out] == ["Personale", "Senza saldo"]
    first, second = out
    assert (first.balance.source, first.balance.value) == ("stima", 8.0)
    assert (first.input_tokens, first.output_tokens) == (1200, 300)
    assert first.service_name.startswith("Anthropic")
    assert second.balance.value is None and (second.input_tokens, second.output_tokens) == (0, 0)


def test_keys_panel_empty_and_only_for_admin(db: Session, profile: Profile, no_keys: None) -> None:
    assert dashboard(db, profile, days=30, pertinent_only=False, now=NOW, admin=True).keys == []
    _key(db, "Personale")
    assert dashboard(db, profile, days=30, pertinent_only=False, now=NOW).keys is None  # chiavi dell'amministratore


def test_keys_panel_query_count_does_not_grow_with_keys(db: Session, profile: Profile, no_keys: None) -> None:
    from sqlalchemy import event

    from searchjob.core.db import engine

    def run() -> int:
        queries: list[str] = []

        def count(*args) -> None:  # noqa: ANN002
            queries.append(args[2])

        event.listen(engine, "before_cursor_execute", count)
        try:
            dashboard(db, profile, days=30, pertinent_only=False, now=NOW, admin=True)
        finally:
            event.remove(engine, "before_cursor_execute", count)
        return len(queries)

    _key(db, "Una")
    run()  # la prima chiamata crea le impostazioni predefinite: non conta
    _key(db, "Due")
    one = run()
    for i in range(8):
        _key(db, f"Altra {i}")
    assert run() == one


@pytest.mark.parametrize(("now", "interview", "shown"), [
    (datetime(2026, 1, 12, 8, tzinfo=UTC), datetime(2026, 1, 14, 13, 48, tzinfo=UTC), "14/01 alle 14:48"),  # inverno: UTC+1
    (datetime(2026, 7, 13, 8, tzinfo=UTC), datetime(2026, 7, 15, 12, 48, tzinfo=UTC), "15/07 alle 14:48"),  # estate: UTC+2
])
def test_todo_interview_time_in_rome(db: Session, profile: Profile, now: datetime, interview: datetime,
                                     shown: str) -> None:
    """L'orario del colloquio (salvato in UTC) si mostra nell'ora di Roma (regola 57)."""
    job = _job(db, profile, days_ago=1, score=80)
    db.add(Application(profile_id=profile.id, job_id=job.id, status="colloquio", interview_at=interview))
    db.commit()
    out = dashboard(db, profile, days=30, pertinent_only=False, now=now)
    assert any(f"Colloquio il {shown}" in t.text for t in out.todo), [t.text for t in out.todo]


def test_pertinent_count_follows_the_vote_threshold_and_top_jobs_have_a_vote(db: Session, profile: Profile) -> None:
    """F8: «Sopra la soglia» cambia con la soglia (voto) e i migliori annunci portano il voto."""
    for score in (95, 66, 64):
        _job(db, profile, days_ago=1, score=score)
    seven = dashboard(db, profile, days=30, pertinent_only=False, now=NOW)
    assert seven.totals.pertinent.value == 2  # soglia di serie: voto 7 = da 65 punti
    assert [(t.score, t.vote) for t in seven.top_jobs] == [(95, 10), (66, 7)]
    cfg = db.exec(select(AppSettings)).first() or AppSettings()
    cfg.score_threshold = 10
    db.add(cfg)
    db.commit()
    assert dashboard(db, profile, days=30, pertinent_only=False, now=NOW).totals.pertinent.value == 1
