import json
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.core import clock
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs.models import Job
from searchjob.mail import imap, replies
from searchjob.mail.imap import AlertMessage
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.mail.replies_cases import AMBIGUOUS, CASES, MIXED

FIX = Path(__file__).parents[1] / "fixtures" / "replies"
API = settings.API_V1_STR


def _msg(subject: str, text: str, sender: str = "Selezione <hr@acmefinta.it>", mid: str | None = None) -> AlertMessage:
    return AlertMessage(sender=sender, subject=subject, html="", text=text,
                        date=datetime(2026, 11, 10, 9, tzinfo=UTC), message_id=mid or uuid.uuid4().hex)


@pytest.fixture()
def env(db: Session) -> dict[str, Any]:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name=f"Risposte {uuid.uuid4().hex[:12]}")
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()

    def app_for(company: str, email: str | None, url: str | None, status: str = "inviata") -> Application:
        job = Job(profile_id=profile.id, url=url, data={"title": "Magazziniere", "company": company,
                                                         "apply_email": email, "apply_url": url})
        db.add(job)
        db.commit()
        a = Application(profile_id=profile.id, job_id=job.id, status=status,
                        sent_at=datetime.now(UTC) - timedelta(days=5))
        db.add(a)
        db.commit()
        return a

    return {"db": db, "profile": profile, "app_for": app_for}


def test_italian_fixtures_classified(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    fake = FakeProvider([json.dumps({"category": "altro", "interview_at": None})] * len(AMBIGUOUS))
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    wrong = [(s, exp, got) for s, t, exp in CASES
             if (got := replies.classify_reply(db, profile.id, _msg(s, t))[0]) != exp]
    assert not wrong, wrong
    assert fake.calls == []  # tutti risolti con le parole chiave, nessuna chiamata AI
    for subject, text in AMBIGUOUS:
        assert replies.classify_reply(db, profile.id, _msg(subject, text))[0] == "altro"
    assert len(fake.calls) == len(AMBIGUOUS)


def test_mixed_signals_never_decided_by_keywords(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    fake = FakeProvider([json.dumps({"category": "conferma", "interview_at": None})] * len(MIXED))
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    assert [replies.classify_reply(db, profile.id, _msg(s, t))[0] for s, t in MIXED] == ["conferma"] * len(MIXED)
    assert len(fake.calls) == len(MIXED)  # casi dubbi: decide lo Smistatore

    def down(conn: Any) -> Any:
        raise runner.AllModelsFailed("giù")
    monkeypatch.setattr(runner, "provider_factory", down)
    # senza AI una conferma mista resta una conferma: lo stato non cambia
    assert {replies.classify_reply(db, profile.id, _msg(s, t))[0] for s, t in MIXED} == {"conferma"}


def test_interview_datetime_parsed() -> None:
    rome, sent = ZoneInfo("Europe/Rome"), datetime(2026, 11, 10, tzinfo=UTC)
    when = replies.parse_interview_at("la invitiamo a un colloquio il 20/11/2026 alle 10:30", sent)
    assert when is not None and when.utcoffset() is not None
    assert (when.astimezone(rome).day, when.astimezone(rome).hour, when.astimezone(rome).minute) == (20, 10, 30)
    assert when.astimezone(UTC).hour == 9  # ora italiana, non UTC
    worded = replies.parse_interview_at("colloquio il 3 dicembre alle ore 15", sent)
    assert worded is not None and (worded.astimezone(rome).month, worded.astimezone(rome).day,
                                    worded.astimezone(rome).hour) == (12, 3, 15)
    # la data della candidatura non è quella del colloquio
    ref = replies.parse_interview_at("Grazie per la candidatura del 03/11. Colloquio il 18/11 alle 15", sent)
    assert ref is not None and (ref.astimezone(rome).month, ref.astimezone(rome).day, ref.year) == (11, 18, 2026)
    assert replies.parse_interview_at("candidatura del 03/11, colloquio giovedì alle 15", sent) is None
    assert replies.parse_interview_at("nessuna data", datetime(2026, 11, 10, tzinfo=UTC)) is None


def test_eml_files_decoded() -> None:
    msg = imap.alert_from_bytes((FIX / "colloquio.eml").read_bytes())
    assert msg.subject == "Invito a colloquio – Magazziniere" and msg.message_id == "<colloquio-1@acmefinta.it>"
    rej = imap.alert_from_bytes((FIX / "rifiuto.eml").read_bytes())
    assert "non è stata selezionata" in replies.message_text(rej)


def test_match_by_domain_and_company(env: dict[str, Any]) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    beta = app_for("Beta Logistica", None, "https://careers.betalogistica.it/job/1")
    assert replies.match_application(db, profile, _msg("Colloquio", "x")) == acme
    assert replies.match_application(db, profile, _msg("Colloquio", "x", "Beta HR <no-reply@betalogistica.it>")) == beta
    gmail = _msg("Candidatura Beta Logistica - colloquio", "x", "Mario <mario.finto@gmail.com>")
    assert replies.match_application(db, profile, gmail) == beta
    assert replies.match_application(db, profile, _msg("Ciao", "x", "Altro <a@sconosciuta.it>")) is None


def test_two_applications_same_company_not_guessed(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    first = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    second = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    assert replies.match_application(db, profile, _msg("Esito", "Purtroppo non è stata selezionata")) is None
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Esito", "Purtroppo la sua candidatura non è stata selezionata.")])
    _account(db, profile)
    assert replies.process_replies(db, profile) == 0
    db.expire_all()
    assert db.get(Application, first.id).status == db.get(Application, second.id).status == "inviata"  # type: ignore[union-attr]


def _account(db: Session, profile: Profile) -> None:
    vault.reset()
    vault.setup("password-test")
    address = f"finto-{uuid.uuid4().hex[:12]}@example.com"
    vault.put_secret(f"smtp:{address}", "segreta")
    db.add(MailAccount(address=address, owner_id=profile.owner_id, smtp_host="smtp.example.com"))
    db.commit()


def test_process_updates_status_once_and_never_downgrades_manual(env: dict[str, Any],
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    beta = app_for("Beta Logistica", "hr@betalogistica.it", None)
    beta.status, beta.status_manual = "offerta", True
    db.add(beta)
    db.commit()
    inbox = [_msg("Invito a colloquio", "La invitiamo a un colloquio il 20/11/2026 alle 10:30.", mid="m1"),
             _msg("Esito", "Purtroppo la sua candidatura non è stata selezionata.", "HR <hr@betalogistica.it>", "m2")]
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: inbox)
    assert replies.process_replies(db, profile) == 2
    db.expire_all()
    acme_now = db.get(Application, acme.id)
    assert acme_now.status == "colloquio" and acme_now.interview_at.day == 20  # type: ignore[union-attr]
    assert db.get(Application, beta.id).status == "offerta"  # stato corretto a mano: mai cambiato
    assert replies.process_replies(db, profile) == 0  # stesse email: già viste


def test_newsletter_and_auto_ack_no_change(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Conferma ricezione candidatura", "Abbiamo ricevuto la sua candidatura."),
        _msg("Newsletter Acme", "Novità. Annulla iscrizione.")])
    replies.process_replies(db, profile)
    db.expire_all()
    assert db.get(Application, acme.id).status == "inviata"  # type: ignore[union-attr]


def test_body_not_stored(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    long_text = "Purtroppo la sua candidatura non è stata selezionata. " + "Dettagli riservati. " * 100
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [_msg("Esito", long_text)])
    replies.process_replies(db, profile)
    events = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == acme.id)).all()
    assert events and all(len(e.detail or "") <= 320 for e in events)


def test_manual_status_endpoint_and_ownership(client: Any, superuser_token_headers: dict[str, str],
                                              normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = client.post(f"{API}/profiles/", json={"name": f"Stato manuale {uuid.uuid4().hex[:12]}"}, headers=superuser_token_headers).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), data={"title": "X"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status="inviata")
    db.add(app)
    db.commit()
    url = f"{API}/applications/{app.id}/status"
    assert client.put(url, json={"status": "offerta"}, headers=normal_user_token_headers).status_code == 404
    assert client.put(url, json={"status": "boh"}, headers=superuser_token_headers).status_code == 422
    r = client.put(url, json={"status": "offerta"}, headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["status"] == "offerta"
    db.expire_all()
    assert db.get(Application, app.id).status_manual is True  # type: ignore[union-attr]


def test_promo_from_company_does_not_change_status(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(runner, "provider_factory",
                        lambda conn: FakeProvider([json.dumps({"category": "altro", "interview_at": None})] * 2))
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Saldi di stagione", "Solo per te il 30% di sconto su tutto il catalogo.", mid="p1")])
    replies.process_replies(db, profile)
    db.expire_all()
    assert db.get(Application, acme.id).status == "inviata"  # type: ignore[union-attr]  # il sollecito resta possibile
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Re: Candidatura Magazziniere", "Buongiorno, la ricontatteremo a breve.", mid="p2")])
    replies.process_replies(db, profile)
    db.expire_all()
    assert db.get(Application, acme.id).status == "risposta"  # type: ignore[union-attr]


def test_inbox_read_only_since_last_time(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    _account(db, profile)
    seen: list[date] = []
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: seen.append(since) or [])
    monkeypatch.setattr(clock, "today_rome", lambda now=None: date(2026, 1, 16))  # niente tempo reale (SB3)
    replies.process_replies(db, profile)
    replies.process_replies(db, profile)
    assert seen == [date(2026, 1, 2), date(2026, 1, 15)]  # 14 giorni la prima volta, poi un giorno di margine


def test_fake_institution_email_flagged(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.notifications.models import Notification
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("INPS: aggiorna i dati del Supporto Formazione e Lavoro", "Clicca qui e inserisci l'IBAN entro oggi.",
             "INPS <avvisi@inps-verifica.com>", "f1")])
    replies.process_replies(db, profile)
    notes = db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                               Notification.kind == "serve_intervento")).all()
    assert any("dominio ufficiale" in (n.body or n.title) and "commissariatodips" in (n.body or "") for n in notes)


def test_current_salary_question_flagged(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications.models import ApplicationEvent
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Re: candidatura", "Per proseguire ci indichi la sua retribuzione attuale e il preavviso. Ci risentiamo per un colloquio.", mid="s1")])
    replies.process_replies(db, profile)
    events = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == acme.id,
                                                    ApplicationEvent.kind == "richiesta_retribuzione")).all()
    assert events and "D.Lgs. 96/2026" in (events[0].detail or "")


def test_real_reply_citing_inps_is_matched(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Invito a colloquio", "La invitiamo a un colloquio il 20/11/2026 alle 10:30. Porti l'estratto "
             "contributivo INPS.", mid="inps1")])
    assert replies.process_replies(db, profile) == 1  # risposta vera: abbinata, non scartata come truffa
    db.expire_all()
    assert db.get(Application, acme.id).status == "colloquio"  # type: ignore[union-attr]


def test_the_reply_event_keeps_the_arrival_time_of_the_email(env: dict[str, Any],
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """L'esito dell'invio (§4.6) conta le risposte arrivate dopo il clic: l'evento ha l'ora della mail, non della
    lettura."""
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Invito a colloquio", "La invitiamo a un colloquio il 20/11/2026 alle 10:30.", mid="arrivo1")])
    assert replies.process_replies(db, profile) == 1
    [event] = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == acme.id,
                                                    ApplicationEvent.kind == "risposta_colloquio")).all()
    assert event.created_at.replace(tzinfo=UTC) == datetime(2026, 11, 10, 9, tzinfo=UTC)


def test_matched_reply_goes_to_contacts(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.contacts.models import Contact, ContactEvent

    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    app = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Invito a colloquio", "La invitiamo a un colloquio il 20/11/2026 alle 10:30.", mid="rubrica1")])
    replies.process_replies(db, profile)
    contact = db.exec(select(Contact).where(Contact.profile_id == profile.id, Contact.email == "hr@acmefinta.it")).one()
    assert contact.expires_at is None and contact.company_name == "Acme Finta Srl"
    assert db.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id)).one().application_id == app.id


def test_automatic_acknowledgement_does_not_create_contact(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.contacts.models import Contact

    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Abbiamo ricevuto la tua candidatura", "Grazie, abbiamo ricevuto la sua candidatura. Messaggio automatico.",
             "Acme Careers <noreply@acmefinta.it>", "ack1")])
    replies.process_replies(db, profile)
    assert db.exec(select(Contact).where(Contact.profile_id == profile.id)).all() == []


def test_subject_cleaned_before_ai(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Anche l'oggetto dell'email arriva allo Smistatore ripulito (analisi S8)."""
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    replies.classify_reply(env["db"], env["profile"].id, _msg("Novità​ per lei", "Un saluto dal nostro ufficio."))
    assert fake.calls and "\\u200b" not in json.dumps(fake.calls)


SIGNED = ("Gentile candidato,\nla ringraziamo: le faremo sapere presto.\nCordiali saluti,\n"
          "Francesca Lombardini\nTalent Acquisition Specialist\nAcme Finta S.p.A.\nTel. 02 1234 5678\n"
          "francesca.lombardini@acmefinta.it\n\nIl 3 nov 2026 Giulia ha scritto:\n> Buongiorno, allego il CV")


def test_signature_and_people_never_reach_the_sorter(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Spec invio automatico avanzato §6.4 (I0): la firma del selezionatore (dati di terzi) e il messaggio citato
    restano sul PC; allo Smistatore arriva solo il corpo, senza referenti e contatti."""
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = SIGNED.replace("Gentile candidato,", "Gentile candidato,\nReferente: Paolo Venturini")
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert fake.calls and "le faremo sapere presto" in sent
    for gone in ("Lombardini", "Talent Acquisition", "1234 5678", "acmefinta.it", "allego il CV", "Venturini"):
        assert gone not in sent, gone


def test_greeting_inside_a_sentence_does_not_cut_the_body(env: dict[str, Any],
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """Falso positivo: una riga lunga che comincia con un saluto non è la firma; il testo dopo arriva allo
    Smistatore."""
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = ("Gentile candidato,\nUn saluto e un aggiornamento: la sua candidatura resta in valutazione presso di noi.\n"
            "Le scriveremo entro venerdì.")
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    assert "Le scriveremo entro venerdì" in json.dumps(fake.calls, ensure_ascii=False)


BODY = "Gentile candidato,\nla sua candidatura è in valutazione.\nLe faremo sapere entro venerdì.\n"
QUOTED = {
    "gmail": "Il giorno mar 3 nov 2026 alle ore 10:00 Giulia Finta <giulia@esempio.it>\nha scritto:\nAllego il CV aggiornato",
    "una riga": "Il 3 nov 2026, Giulia Finta ha scritto:\nAllego il CV aggiornato",
    "inglese": "On Tue, Nov 3, 2026 at 10:00 AM Giulia Finta wrote:\nAllego il CV aggiornato",
    "outlook": "Da: Giulia Finta\nInviato: martedì 3 novembre 2026 10:00\nA: Selezione\nOggetto: Candidatura\n"
               "Allego il CV aggiornato",
    "originale": "-----Messaggio originale-----\nAllego il CV aggiornato",
}


@pytest.mark.parametrize("sign_off", ["Grazie,", "Grazie!", "Buona giornata", "Buona giornata, Francesca",
                                      "Best,", "Thanks,", "Thanks, Francesca"])
def test_short_thanks_sign_off_cuts_the_signature(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                  sign_off: str) -> None:
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = BODY + f"{sign_off}\nFrancesca Lombardini\nTalent Acquisition Specialist\nTel. 02 1234 5678"
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "entro venerdì" in sent and "Lombardini" not in sent and "Talent Acquisition" not in sent


def test_thanks_at_the_start_of_a_sentence_does_not_cut(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Falso positivo: «Grazie per…» e «Best practice…» aprono una frase, non la firma."""
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = ("Gentile candidato,\nGrazie per la candidatura.\nBest practice: rispondiamo a tutti.\n"
            "Grazie, la contatteremo presto.\nLa invitiamo a completare il questionario online.")
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    assert "completare il questionario" in json.dumps(fake.calls, ensure_ascii=False)


@pytest.mark.parametrize("quote", QUOTED, ids=list(QUOTED))
def test_quoted_message_without_greeting_never_reaches_the_sorter(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                                  quote: str) -> None:
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", BODY + "\n" + QUOTED[quote]))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "entro venerdì" in sent and "Allego il CV" not in sent and "Finta" not in sent


def test_quoted_lines_dropped_and_reply_between_kept(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = BODY + "> Allego il CV aggiornato\n> Resto a disposizione\nPer ora non serve altro, grazie."
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "Allego il CV" not in sent and "Resto a disposizione" not in sent and "non serve altro" in sent


def test_quote_headers_inside_the_body_are_not_cut(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Falso positivo: «ha scritto:» seguito dal testo sulla stessa riga e un «Da:» senza intestazione dopo."""
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = (BODY + "Il nostro responsabile ha scritto: la candidatura passa al secondo turno.\n"
            "Da: lunedì potrà accedere al portale.\nTroverà lì il calendario.")
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "secondo turno" in sent and "accedere al portale" in sent and "calendario" in sent


def test_signature_after_the_dash_separator_never_reaches_the_sorter(env: dict[str, Any],
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([json.dumps({"category": "altro"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    text = ("Gentile candidato,\nabbiamo letto il suo profilo.\nLa posizione è ancora aperta.\nle faremo sapere presto."
            "\n-- \nFrancesca Lombardini\nTalent Acquisition")
    replies.classify_reply(env["db"], env["profile"].id, _msg("Aggiornamento", text))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "le faremo sapere presto" in sent and "Lombardini" not in sent


def test_ai_classification_runs_without_open_writes(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """B15: durante la chiamata AI non restano scritture SQLite aperte (gli altri non aspettano 30 s)."""
    from tests.utils.locks import write_lock_free

    db, profile = env["db"], env["profile"]
    _account(db, profile)
    env["app_for"]("Acme Finta Srl", "hr@acmefinta.it", None)
    free: list[bool] = []

    def spy(session, profile_id, msg):  # type: ignore[no-untyped-def]
        free.append(write_lock_free())
        return "colloquio", None

    monkeypatch.setattr(replies, "classify_reply", spy)
    inbox = [_msg("Colloquio", "La invitiamo a un colloquio.", mid=f"lock-{uuid.uuid4().hex}")]
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: inbox)
    replies.process_replies(db, profile)
    assert free == [True]


def test_outside_application_confirmed_by_mail_once(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """F24: «Inviata (segnata da te)» si chiude quando la posta trova una risposta dell'azienda; una volta sola."""
    from searchjob.applications import outside

    db, profile = env["db"], env["profile"]
    _account(db, profile)
    app = outside.record(db, profile, title="Cuoco", company="Trattoria Finta", channel="passaparola",
                         day=clock.today_rome() - timedelta(days=2))
    inbox = [_msg("Conferma ricezione candidatura Trattoria Finta", "Abbiamo ricevuto la sua candidatura.",
                  "Trattoria <no-reply@trattoriafinta.it>", "o1"),
             _msg("Re: Cuoco Trattoria Finta", "Grazie, la richiamiamo.", "Trattoria <sala@trattoriafinta.it>", "o2")]
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: inbox)
    replies.process_replies(db, profile)
    db.expire_all()
    kinds = [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)).all()]
    assert kinds.count("conferma_da_posta") == 1
    assert db.get(Application, app.id).status == "inviata"  # type: ignore[union-attr]  # lo stato non cambia


def test_sent_by_app_never_gets_mail_confirmation_event(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Falso positivo: l'evento serve solo alle candidature segnate a mano, non a quelle inviate da SearchJob."""
    db, profile, app_for = env["db"], env["profile"], env["app_for"]
    _account(db, profile)
    acme = app_for("Acme Finta Srl", "hr@acmefinta.it", None)
    monkeypatch.setattr(replies, "fetch_inbox", lambda account, password, since: [
        _msg("Conferma ricezione candidatura", "Abbiamo ricevuto la sua candidatura.")])
    replies.process_replies(db, profile)
    kinds = [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == acme.id)).all()]
    assert "conferma_da_posta" not in kinds


class _Reached(Exception):
    pass


def test_first_poll_reads_even_right_after_boot(monkeypatch: pytest.MonkeyPatch) -> None:
    """`time.monotonic()` su Windows conta dall'accensione: con il PC acceso da due minuti il primo giro legge lo
    stesso (prima aspettava un'ora), il secondo entro l'ora no."""
    monkeypatch.setattr(replies, "_last_poll", replies._last_poll)  # valore iniziale, rimesso a posto alla fine
    monkeypatch.setattr(replies.time, "monotonic", lambda: 120.0)
    opened: list[bool] = []

    def session(*_a: Any) -> Any:
        opened.append(True)
        raise _Reached

    monkeypatch.setattr(replies, "Session", session)
    with pytest.raises(_Reached):
        replies.poll_replies()
    replies.poll_replies()  # mezz'ora dopo no: al massimo una lettura l'ora
    assert opened == [True]
