"""«Andamento»: confronto fra periodi, consigli a regole, testo AI a lista consentita (spec funzioni §2.9, T10b)."""

import json
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.insights import advice, compare, proposals
from searchjob.insights import report as report_mod
from searchjob.insights.metrics import GroupRate, soglie
from searchjob.jobs import concorsi as concorsi_mod
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

NOW = datetime(2026, 12, 7, 12, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Cmp {uuid.uuid4().hex[:12]}", sheet={})
    db.add(p)
    db.commit()
    return p


def _app(db: Session, profile: Profile, days_ago: int, *, reply_after: int | None = None,
         kind: str = "risposta_colloquio", now: datetime = NOW) -> Application:
    sent = now - timedelta(days=days_ago)
    job = Job(profile_id=profile.id, source="adzuna", data={"title": "Magazziniere"}, created_at=sent)
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="inviata", sent_at=sent)
    db.add(app)
    db.commit()
    if reply_after is not None:
        db.add(ApplicationEvent(application_id=app.id, kind=kind, created_at=sent + timedelta(days=reply_after)))
        db.commit()
    return app


def _report(db: Session, profile: Profile) -> report_mod.AndamentoReport:
    return report_mod.report(db, profile, NOW - timedelta(days=90), NOW)


def _rate(key: str, n: int, any_rate: float) -> GroupRate:
    return GroupRate(key=key, n=n, any_rate=any_rate, positive_rate=0, interview_rate=0, avg_reply_days=None)


def _restricted() -> report_mod.AndamentoReport:
    empty = report_mod.AndamentoReport(
        start=NOW - timedelta(days=90), end=NOW,
        funnel=report_mod.AndamentoFunnel(steps=[report_mod.AndamentoStep(key="candidati", count=3)]),
        groups={"fonte": [_rate("spontanea · Ditta Segreta", 3, 0.1), _rate("spontanea · osm", 2, 0.2),
                          _rate("adzuna", 1, 0)]},
        auto=report_mod.AndamentoAuto(), capo_minutes=report_mod.AndamentoCapoMinutes(average=17.5, applications=2),
        ai_cost=report_mod.AndamentoAiCost(),
        pay=report_mod.AndamentoPay(items=[report_mod.AndamentoPayRow(application_id=uuid.uuid4(), ral=31337)]),
        skills=report_mod.AndamentoSkills(items=[report_mod.AndamentoMissingSkill(label="Carrellista segreto", count=4)]),
        concorsi=report_mod.AndamentoConcorsi(items=[report_mod.AndamentoConcorso(title="Bando riservato", deadline=date(2027, 1, 2))]))
    return empty


SECRETS = ("31337", "31.337", "Carrellista segreto", "Bando riservato", "17.5", "Ditta Segreta")


def test_compare_activity_and_cohorts(db: Session, profile: Profile) -> None:
    _app(db, profile, 3)
    _app(db, profile, 5)
    _app(db, profile, 20, reply_after=3)  # coorte recente (14–28 giorni fa)
    _app(db, profile, 22, reply_after=18)  # risposta oltre i 14 giorni: non conta
    _app(db, profile, 35, reply_after=2, kind="risposta_rifiuto")  # coorte di prima
    _app(db, profile, 36, reply_after=2, kind="risposta_conferma")  # la conferma non è una risposta
    c = compare.compare(db, profile, NOW)
    rows = {r.key: (r.current, r.previous) for r in c.rows}
    assert rows == {"trovati": (2, 2), "analizzati": (0, 0), "candidati": (2, 2),
                    "risposte": (1, 1), "colloqui": (1, 0)}
    assert (c.cohort_current, c.cohort_previous) == (2, 2) and c.reason is None


def test_compare_empty(db: Session, profile: Profile) -> None:
    c = compare.compare(db, profile, NOW)
    assert c.reason and all(r.current == r.previous == 0 for r in c.rows)


def test_one_notification_every_two_weeks(db: Session, profile: Profile) -> None:
    now = datetime.now(UTC)
    _app(db, profile, 3, now=now)

    def mine() -> list[Notification]:
        return list(db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                       Notification.kind == "andamento")))

    compare.send_reports(db, now=now)
    assert len(mine()) == 1 and "Candidature inviate: 1" in (mine()[0].body or "")
    for days, expected in ((12, 1), (14, 2)):  # l'avviso invecchia: l'orologio del database non si sposta
        note = mine()[0]
        note.created_at = now - timedelta(days=days)
        db.add(note)
        db.commit()
        compare.send_reports(db, now=now)
        assert len(mine()) == expected


def test_one_failing_profile_does_not_stop_the_others(db: Session, profile: Profile,
                                                      monkeypatch: pytest.MonkeyPatch,
                                                      caplog: pytest.LogCaptureFixture) -> None:
    now = datetime.now(UTC)
    other = Profile(owner_id=profile.owner_id, name=f"Cmp {uuid.uuid4().hex[:12]}", sheet={})
    db.add(other)
    db.commit()
    _app(db, profile, 3, now=now)
    _app(db, other, 3, now=now)
    mine, real = (profile.id, other.id), compare.compare
    broken: list[uuid.UUID] = []

    def flaky(session: Session, p: Profile, end: datetime) -> compare.AndamentoComparison:
        if p.id in mine and not broken:
            broken.append(p.id)
            raise RuntimeError("rotto")
        return real(session, p, end)

    monkeypatch.setattr(compare, "compare", flaky)
    compare.send_reports(db, now=now)
    notified = set(db.exec(select(Notification.profile_id).where(Notification.kind == "andamento")))
    assert len(broken) == 1 and set(mine) - notified == set(broken)
    assert "Avviso di andamento" in caplog.text


def test_no_notification_without_activity(db: Session, profile: Profile) -> None:
    compare.send_reports(db)
    assert not db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                  Notification.kind == "andamento")).first()


def test_min_n_has_one_source() -> None:
    assert proposals.MIN_N == soglie()["min_n"] == 15


@pytest.mark.parametrize("n,enough", [(14, False), (15, True)])
def test_channel_compared_only_with_enough_sends(db: Session, profile: Profile, n: int, enough: bool) -> None:
    r = _restricted()
    r.groups = {"canale": [_rate("email", n, 0.05), _rate("modulo", 15, 0.4)]}
    texts = [c.text for c in advice.advise(db, profile, r) if c.key == "canale"]
    assert len(texts) == 1
    assert ("email" in texts[0] and "modulo" not in texts[0]) is enough
    assert (f"dati insufficienti ({n} su 15)" in texts[0]) is not enough


def test_small_difference_is_no_advice(db: Session, profile: Profile) -> None:
    r = _restricted()
    r.groups = {"canale": [_rate("email", 20, 0.31), _rate("modulo", 20, 0.4)]}
    assert not [c for c in advice.advise(db, profile, r) if c.key == "canale"]


@pytest.mark.parametrize("n,enough", [(29, False), (30, True)])
def test_variants_follow_settings(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch, n: int,
                                  enough: bool) -> None:
    from searchjob.settings.service import get_settings, update_settings

    before = get_settings(db).exp_min_n
    update_settings(db, {"exp_min_n": 30})
    monkeypatch.setattr(advice, "counts", lambda *_: {"A": (1, n), "B": (20, n)})
    try:
        texts = " ".join(c.text for c in advice.advise(db, profile, _restricted()) if c.key == "variante")
    finally:
        update_settings(db, {"exp_min_n": before})
    assert ("va meglio" in texts) is enough
    assert (f"dati insufficienti ({n} su 30)" in texts) is not enough


def test_benchmark_only_from_twenty_sends(db: Session, profile: Profile) -> None:
    r = _restricted()
    assert not [c for c in advice.advise(db, profile, r) if c.key == "confronto_esterno"]
    r.funnel.steps = [report_mod.AndamentoStep(key="candidati", count=20)]
    note = next(c.text for c in advice.advise(db, profile, r) if c.key == "confronto_esterno")
    assert "Huntr" in note and "non Italia" in note


def test_waiting_beyond_the_typical_time(db: Session, profile: Profile) -> None:
    for days in (2, 4, 6):
        _app(db, profile, 40, reply_after=days)
    _app(db, profile, 20)
    _app(db, profile, 2)
    text = next(c.text for c in advice.advise(db, profile, _report(db, profile)) if c.key == "tempi")
    assert text.startswith("1 candidatur")


def test_empty_profile_no_error_no_call(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "provider_factory", lambda conn: pytest.fail("nessuna chiamata"))
    r = _report(db, profile)
    found = advice.advise(db, profile, r)
    lines, from_ai = advice.write(db, profile, r, found)
    assert not from_ai and all("{" not in line for line in lines)


def _cloud(db: Session, monkeypatch: pytest.MonkeyPatch, answer: str) -> FakeProvider:
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps({"risposta": answer})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_restricted_numbers_never_leave_and_are_filled_locally(db: Session, profile: Profile,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    r = _restricted()
    found = [advice.Consiglio(key="stipendio", text="Stipendio offerto: {ral}."),
             advice.Consiglio(key="competenze", text="Ti mancano: {competenze}."),
             advice.Consiglio(key="concorsi", text="Concorsi adatti: {concorsi}.")]
    assert {c.key for c in advice.advise(db, profile, r)} >= {"stipendio", "competenze", "concorsi"}
    fake = _cloud(db, monkeypatch, "- Guarda lo stipendio: {ral}.\n- Studia {competenze}.\n- Prova {concorsi}.")
    lines, from_ai = advice.write(db, profile, r, found)
    assert from_ai
    assert "31.337" in lines[0] and "Carrellista segreto" in lines[1] and "Bando riservato" in lines[2]
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert not [s for s in SECRETS if s in sent]
    payload = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert set(payload) == {"compito", "funnel", "groups", "consigli"}
    assert [g["gruppo"] for g in payload["groups"]["fonte"]] == ["spontanea", "spontanea · osm", "adzuna"]


@pytest.mark.parametrize("answer", [
    "- Senza il segnaposto.",
    "- Stipendio {ral}.\n- Riga in più.",
    "- Stipendio {ral}, il 40% meglio.",  # numero inventato
    "- Stipendio {ral} e {competenze}.",
    "- Stipendio «portale» {ral}.",  # nome cambiato
])
def test_ai_text_that_changes_facts_is_dropped(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                               answer: str) -> None:
    _cloud(db, monkeypatch, answer)
    lines, from_ai = advice.write(db, profile, _restricted(),
                                  [advice.Consiglio(key="stipendio", text="Stipendio «email» offerto: {ral}.")])
    assert not from_ai and lines[0].startswith("Stipendio «email» offerto: RAL 31.337")


def test_ai_down_gives_the_template(db: Session, profile: Profile) -> None:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    lines, from_ai = advice.write(db, profile, _restricted(),
                                  [advice.Consiglio(key="competenze", text="Ti mancano: {competenze}.")])
    assert not from_ai and lines == ["Ti mancano: Carrellista segreto (4 annunci)."]


def test_report_lists_only_compatible_concorsi(db: Session, profile: Profile,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.jobs.concorsi import ConcorsoRow

    def row(title: str, esito: str) -> ConcorsoRow:
        return ConcorsoRow(job_id=uuid.uuid4(), ente="Comune finto", titolo=title, scadenza="2027-01-10", url=None,
                           fonte="inpa", requisiti=[], esito=esito, seguito=False, valutato=False, pdf=False,
                           ai_letto=False, ai_possibile=False)

    seen = []

    def fake(_session: Session, _profile: Profile, filters: object) -> list[ConcorsoRow]:
        seen.append(filters)
        return [row("Operaio", "ok")]

    monkeypatch.setattr(concorsi_mod, "list_concorsi", fake)
    concorsi = _report(db, profile).concorsi
    assert [(c.title, c.deadline) for c in concorsi.items] == [("Operaio", date(2027, 1, 10))]
    assert (seen[0].esito, seen[0].scadenza) == ("ok", "aperte") and concorsi.reason is None


def test_compare_ignores_unscored_group() -> None:
    from searchjob.insights import advice

    rates = [_rate("n.d.", 50, 0.0), _rate("alto", 20, 0.4), _rate("medio", 20, 0.4)]
    assert advice._compare_group("voto", "Fascia di voto", rates) is None
