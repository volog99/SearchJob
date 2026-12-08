"""«Da solo» sceglie il canale con `choose_channel` (spec dell'invio automatico §4.2) e scrive la riga dell'informativa
al primo contatto (§6.4). Solo provider e mailer finti: nessun invio reale."""

import json
import uuid

import pytest
from sqlmodel import Session, select

from searchjob import jobs
from searchjob.ai import runner
from searchjob.applications import channel, gate, preview, privacy_note
from searchjob.applications import quick_apply as qa
from searchjob.applications.letter import Letter
from searchjob.applications.send import send_preview
from searchjob.contacts.ingest import record_sent
from searchjob.cv import Cited
from searchjob.jobs.contacts import save_contacts
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.applications import test_quick_apply as _quick
from tests.fakes.fake_provider import FakeProvider

env = _quick.env
REFERENT = "Cercasi carrellista. Referente: Giulia Rossi (giulia.rossi@ditta-finta.example)."


@pytest.fixture(autouse=True)
def _engine_on(db: Session, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    update_settings(db, {"auto_apply": True}, log=False)
    yield
    update_settings(db, {"auto_apply": None}, log=False)


def _job(db: Session, profile: Profile, raw: str, **data: str) -> Job:
    job = Job(profile_id=profile.id, status="pronto", raw_text=raw,
              data={"title": "Carrellista", "company": f"Ditta {uuid.uuid4().hex[:12]}", **data})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=90))
    db.commit()
    return job


def _fake():  # type: ignore[no-untyped-def]
    return runner.provider_factory(None)  # type: ignore[arg-type]


def test_referent_gets_the_email_and_the_ai_never_sees_him(env) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    job = _job(db, profile, REFERENT, description=REFERENT)  # l'annuncio non indica un canale
    save_contacts(db, job)
    app = qa.quick_apply(db, profile, job.id, auto=True)
    shown = preview.latest(db, app)
    assert shown is not None, app.reason
    assert shown.recipient == "giulia.rossi@ditta-finta.example"
    assert shown.body.startswith("Gentile Giulia Rossi,") and "Gentili responsabili" not in shown.body
    sent = _fake().sent_text()
    assert sent and "Giulia" not in sent and "giulia.rossi" not in sent  # dati di terzi: mai al provider


def _selector_says_yes(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Dopo la lettera il Selezionatore (finto) dà il via libera: nessun token vero."""
    fake = FakeProvider([json.dumps(_quick.TAILOR), json.dumps(_quick.LETTER),
                         json.dumps({"voto": 8, "debolezze": [], "blocca": False})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)


def test_referent_letter_keeps_its_citations_and_leaves_by_itself(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Il saluto al referente (I3) non perde le voci della scheda citate (§6.5): la lettera supera `gate.pre` e
    parte, invece di fermarsi sempre per la fedeltà."""
    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    _selector_says_yes(monkeypatch)
    job = _job(db, profile, REFERENT, description=REFERENT)
    save_contacts(db, job)
    app = qa.quick_apply(db, profile, job.id, auto=True)
    shown = preview.latest(db, app)
    assert shown is not None and shown.body.startswith("Gentile Giulia Rossi,"), app.reason
    assert shown.cited  # le frasi con la voce della scheda restano dopo il saluto
    verdict = gate.pre(db, profile, app, shown)
    assert verdict.ok, verdict.reasons
    sent = send_preview(db, profile, app, shown.id, user_email="auto")
    assert sent.status == "inviata", sent.reason
    assert env["mail"].sent and env["mail"].sent[-1]["to"] == "giulia.rossi@ditta-finta.example"


def test_rewritten_letter_keeps_the_referent_greeting(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Il Selezionatore fa rifare la lettera (§4.7): la nuova resta indirizzata al referente, scritto in locale, e
    con le voci della scheda citate supera `gate.pre` fino all'invio."""
    from searchjob.applications import letter as letter_mod
    from searchjob.applications import selector

    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    job = _job(db, profile, REFERENT, description=REFERENT)
    save_contacts(db, job)
    app = qa.quick_apply(db, profile, job.id, auto=True)
    shown = preview.latest(db, app)
    assert shown is not None and shown.body.startswith("Gentile Giulia Rossi,"), app.reason
    rewritten = Letter(["Gentili responsabili,", "Lavoro come carrellista presso Logistica Nord."])
    rewritten.cited = (Cited("Lavoro come carrellista presso Logistica Nord.", "work[0]"),)
    monkeypatch.setattr(letter_mod, "write_letter", lambda *a, **k: rewritten)
    again = selector.rewrite(db, profile, app, shown, ("Lettera generica",))
    assert again is not None and again.recipient == shown.recipient
    assert again.body.startswith("Gentile Giulia Rossi,\n\nLavoro come carrellista presso Logistica Nord.")
    assert "Gentili responsabili" not in again.body
    assert again.cited == rewritten.cited
    sent = _fake().sent_text()
    assert "Giulia" not in sent and "giulia.rossi" not in sent  # il nome resta in locale
    _selector_says_yes(monkeypatch)
    verdict = gate.pre(db, profile, app, again)
    assert verdict.ok, verdict.reasons
    assert send_preview(db, profile, app, again.id, user_email="auto").status == "inviata"


def test_rewritten_letter_to_the_ad_email_gets_no_referent_name(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Falso positivo: c'è un referente nei contatti ma l'email è quella dell'annuncio, il saluto resta generico."""
    from searchjob.applications import letter as letter_mod
    from searchjob.applications import selector

    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    job = _job(db, profile, REFERENT, description=REFERENT, apply_channel="email",
               apply_email="selezione@ditta-finta.example")
    save_contacts(db, job)
    app = qa.quick_apply(db, profile, job.id, auto=True)
    shown = preview.latest(db, app)
    assert shown is not None
    monkeypatch.setattr(letter_mod, "write_letter",
                        lambda *a, **k: ["Gentili responsabili,", "Lettera rifatta e mirata."])
    again = selector.rewrite(db, profile, app, shown, ("Lettera generica",))
    assert again is not None and again.body.startswith("Gentili responsabili,") and "Giulia" not in again.body


def test_greeting_replaces_only_a_generic_greeting() -> None:
    assert qa.greet(["Gentili responsabili,", "Sono carrellista."], "Giulia Rossi") == [
        "Gentile Giulia Rossi,", "Sono carrellista."]
    # falso positivo: «Carrellista…» comincia come «Cara» ma non è un saluto, resta
    assert qa.greet(["Carrellista con patente B.", "Disponibile da subito."], "Giulia Rossi") == [
        "Gentile Giulia Rossi,", "Carrellista con patente B.", "Disponibile da subito."]
    assert qa.greet([], "Giulia Rossi") == ["Gentile Giulia Rossi,"]  # lettera vuota: nessun errore
    letter = Letter(["Gentili responsabili,", "Sono carrellista."])
    letter.cited = (Cited("Sono carrellista.", "work[0]"),)
    greeted = qa.greet(letter, "Giulia Rossi")
    assert isinstance(greeted, Letter) and greeted.cited == letter.cited  # le voci citate restano (§6.5)


def test_ad_email_wins_over_the_referent(env) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    job = _job(db, profile, REFERENT, description=REFERENT, apply_channel="email",
               apply_email="selezione@ditta-finta.example")
    save_contacts(db, job)
    shown = preview.latest(db, qa.quick_apply(db, profile, job.id, auto=True))
    assert shown is not None and shown.recipient == "selezione@ditta-finta.example"
    assert "Gentile Giulia" not in shown.body


@pytest.mark.parametrize(("url", "reason"), [
    ("https://ditta.wd3.myworkdayjobs.com/careers/job/1", jobs.BY_HAND_ACCOUNT),
    ("https://www.linkedin.com/jobs/view/1", jobs.BY_HAND_PORTAL),
])
def test_site_by_hand_stops_before_preparing(env, url: str, reason: str) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    job = _job(db, profile, "Cercasi carrellista", apply_channel="form", apply_url=url)
    app = qa.quick_apply(db, profile, job.id, auto=True)
    assert app.status == "serve_intervento" and app.reason == reason
    assert _fake().calls == []  # nessun token speso


def test_no_channel_and_no_referent_is_by_hand(env) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    job = _job(db, profile, "Cercasi carrellista. Info: info@ditta-finta.example")
    save_contacts(db, job)
    app = qa.quick_apply(db, profile, job.id, auto=True)
    assert app.status == "serve_intervento" and app.reason == channel.NO_CHANNEL and _fake().calls == []


def test_switch_off_sends_nothing_by_itself(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    monkeypatch.setattr(gate, "REGISTERED_PIECES", frozenset())
    app = qa.quick_apply(db, profile, env["job"].id, auto=True)
    assert app.status == "serve_intervento" and app.reason == channel.SWITCHED_OFF and _fake().calls == []


def test_privacy_line_only_at_the_first_contact_and_only_by_itself(env) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    first = preview.latest(db, qa.quick_apply(db, profile, env["job"].id, auto=True))
    assert first is not None and first.body.rstrip().endswith(privacy_note.LINE)
    assert privacy_note.STATUS == "da_confermare"  # finché il testo di legge non è verificato (scelta 4A)
    record_sent(db, profile.id, "hr@azienda.it", "Candidatura", None)  # c'è già stato un contatto
    again = _job(db, profile, "Cercasi carrellista", apply_channel="email", apply_email="hr@azienda.it")
    second = preview.latest(db, qa.quick_apply(db, profile, again.id, auto=True))
    assert second is not None and privacy_note.LINE not in second.body
    other = _job(db, profile, "Cercasi carrellista", apply_channel="email", apply_email="lavoro@altra.example")
    by_hand = preview.latest(db, qa.quick_apply(db, profile, other.id))  # clic del capo: testo di prima
    assert by_hand is not None and privacy_note.LINE not in by_hand.body


def test_empty_profile_by_itself_stops_without_errors(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}")
    db.add(empty)
    db.commit()
    job = _job(db, empty, REFERENT, description=REFERENT)
    save_contacts(db, job)
    app = qa.quick_apply(db, empty, job.id, auto=True)
    assert app.status in ("serve_intervento", preview.KIND)


def test_rewritten_letter_keeps_signature_and_custom_privacy_note(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.applications import letter as letter_mod
    from searchjob.applications import privacy_note, redact, selector
    from searchjob.settings.service import update_settings

    db, profile = env["db"], env["profile"]
    _quick._account(db, profile.owner_id)
    update_settings(db, {"privacy_note": "Dati usati solo per questa candidatura."}, log=False)
    try:
        job = _job(db, profile, REFERENT, description=REFERENT)
        save_contacts(db, job)
        app = qa.quick_apply(db, profile, job.id, auto=True)
        shown = preview.latest(db, app)
        assert shown is not None
        custom = privacy_note.line(db)
        assert shown.body.endswith(custom)
        tail = selector.split_signature(shown.body, redact.Known.of(profile), custom)[1]
        assert tail.strip() != custom  # c'è anche la firma
        monkeypatch.setattr(letter_mod, "write_letter",
                            lambda *a, **k: ["Gentili responsabili,", "Lettera rifatta e mirata."])
        again = selector.rewrite(db, profile, app, shown, ("Lettera generica",))
        assert again is not None and again.body.endswith(tail)
    finally:
        update_settings(db, {"privacy_note": None}, log=False)
