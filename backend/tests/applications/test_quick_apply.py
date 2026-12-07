import json
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import preview
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.applications.send import send_preview
from searchjob.core import files
from searchjob.core.audit import Audit
from searchjob.core.vault import vault
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.applications.clicks import apply_and_send
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]}
TAILOR = {"label": "Carrellista", "summary": "Carrellista con patente B.", "skills_order": [], "highlights": {}}
# il Copywriter cita la voce della scheda dopo ogni frase con un fatto (spec dell'invio §6.5); il testo resta pulito
LETTER = {"paragraphs": ["Gentili responsabili,", "sono un carrellista con patente B. [[work[0]+patenti[0]]]"]}


@pytest.fixture()
def env(db: Session, tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(MailAccount))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="QA", sheet=SHEET, contacts={"email": "marco@mail.it"})  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    job = Job(profile_id=profile.id, status="pronto", raw_text="Cercasi carrellista. Inviare CV a hr@azienda.it",
              data={"title": "Carrellista", "company": "Azienda", "apply_channel": "email", "apply_email": "hr@azienda.it"})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=80))
    db.commit()
    fake = FakeProvider([json.dumps(TAILOR), json.dumps(LETTER)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    mail = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    return {"db": db, "profile": profile, "job": job, "mail": mail}


def _account(db: Session, owner_id) -> None:  # type: ignore[no-untyped-def]
    db.add(MailAccount(address="marco@mail.it", smtp_host="smtp.mail.it", owner_id=owner_id))
    db.commit()
    vault.put_secret("smtp:marco@mail.it", "app-password")


def test_no_smtp_account_serve_intervento(env) -> None:  # type: ignore[no-untyped-def]
    app = apply_and_send(env["db"], env["profile"], env["job"].id)
    assert app.status == "serve_intervento" and "account email" in app.reason and app.stop_code == "senza_canale"


def test_successful_send_records_audit_and_attachments(env) -> None:  # type: ignore[no-untyped-def]
    _account(env["db"], env["profile"].owner_id)
    app = apply_and_send(env["db"], env["profile"], env["job"].id, user_email="admin@example.com")
    assert app.status == "inviata", app.reason
    assert app.sent_by == "capo"  # «Conferma» del capo, non «Da solo» («Andamento»)
    sent = env["mail"].sent[0]
    assert sent["to"] == "hr@azienda.it" and sent["attachments"][0].endswith(".pdf") and "Gentili" in sent["body"]
    assert env["db"].exec(select(Audit).where(Audit.to == "hr@azienda.it")).first() is not None


def test_double_quick_apply_single_application(env) -> None:  # type: ignore[no-untyped-def]
    _account(env["db"], env["profile"].owner_id)
    a = apply_and_send(env["db"], env["profile"], env["job"].id)
    b = apply_and_send(env["db"], env["profile"], env["job"].id)
    assert a.id == b.id and len(env["mail"].sent) == 1
    assert len(env["db"].exec(select(Application).where(Application.job_id == env["job"].id)).all()) == 1


def test_empty_profile_serve_intervento_no_exception(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name="Vuoto")  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    job = Job(profile_id=empty.id, data={"title": "X"}, status="pronto")
    db.add(job)
    db.commit()
    app = apply_and_send(db, empty, job.id)
    assert app.status == "serve_intervento" and app.reason


def test_identity_doc_requested_never_auto_attached(env) -> None:  # type: ignore[no-untyped-def]
    _account(env["db"], env["profile"].owner_id)
    job = env["job"]
    job.raw_text = "Carrellista. Allegare copia della carta d'identità e CV a hr@azienda.it"
    env["db"].add(job)
    env["db"].commit()
    app = apply_and_send(env["db"], env["profile"], job.id)
    assert app.status == "serve_intervento" and "documento d'identità" in app.reason and env["mail"].sent == []


def test_fidelity_error_blocks_send(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _account(env["db"], env["profile"].owner_id)
    bad = FakeProvider([json.dumps({**TAILOR, "summary": "Carrellista con 30 anni di esperienza"})] * 6)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: bad)
    app = apply_and_send(env["db"], env["profile"], env["job"].id)
    assert app.status == "serve_intervento" and "fedeltà" in app.reason and env["mail"].sent == []
    assert (app.stop_code, app.sent_by) == ("fedelta", None)


def test_scam_flag_requires_confirmation(env) -> None:  # type: ignore[no-untyped-def]
    _account(env["db"], env["profile"].owner_id)
    match = env["db"].get(JobMatch, env["job"].id)
    match.scam_flags = ["Annuncio anonimo"]
    env["db"].add(match)
    env["db"].commit()
    first = apply_and_send(env["db"], env["profile"], env["job"].id)
    assert first.status == "serve_intervento" and "truffa" in first.reason and first.stop_code == "truffa"
    confirmed = apply_and_send(env["db"], env["profile"], env["job"].id, accept_risk=True)
    assert confirmed.status == "inviata" and confirmed.id == first.id


def test_mail_settings_and_apply_api(env, client, normal_user_token_headers) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core.config import settings

    api, h = settings.API_V1_STR, normal_user_token_headers
    r = client.put(f"{api}/settings/mail", headers=h, json={"address": "marco@mail.it", "smtp_host": "smtp.mail.it",
                                                           "password": "app-pass"})
    assert r.status_code == 200 and "app-pass" not in client.get(f"{api}/settings/mail", headers=h).text
    assert client.post(f"{api}/settings/mail/marco@mail.it/test", headers=h).status_code == 200
    assert env["mail"].sent[-1]["to"] == "marco@mail.it"


def test_sent_application_never_resent_from_retry(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    _account(db, env["profile"].owner_id)
    app = apply_and_send(db, env["profile"], env["job"].id)
    app.status, app.reason = "serve_intervento", "L'azienda chiede documenti o informazioni: rispondi tu"
    db.add(app)
    db.commit()
    for resend in (False, True):
        again = apply_and_send(db, env["profile"], env["job"].id, resend=resend)
        assert again.status == "serve_intervento" and "documenti" in again.reason
    assert len(env["mail"].sent) == 1


@pytest.mark.parametrize("mark", ["invio_in_corso", "percorso_avviato"])  # un «Avanti» che può registrare (I4b)
def test_maybe_sent_needs_explicit_resend(env, mark: str) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    app = apply_and_send(db, env["profile"], env["job"].id)  # nessun account: si ferma
    db.add(ApplicationEvent(application_id=app.id, kind=mark))
    db.commit()
    _account(db, env["profile"].owner_id)
    again = apply_and_send(db, env["profile"], env["job"].id)
    assert again.status == "serve_intervento" and "già stata inviata" in again.reason and env["mail"].sent == []
    assert apply_and_send(db, env["profile"], env["job"].id, resend=True).status == "inviata"


def test_sent_application_goes_to_contact_history(env) -> None:  # type: ignore[no-untyped-def]
    from searchjob.contacts.models import Contact, ContactEvent

    _account(env["db"], env["profile"].owner_id)
    app = apply_and_send(env["db"], env["profile"], env["job"].id, user_email="admin@example.com")
    contact = env["db"].exec(select(Contact).where(Contact.profile_id == env["profile"].id,
                                                   Contact.email == "hr@azienda.it")).one()
    [ev] = env["db"].exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id)).all()
    assert ev.kind == "email_inviata" and ev.application_id == app.id


def test_link_alive_uses_the_search_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Analisi S5 e B9: niente lettura diretta; vivo salvo 404/410; portali vietati e reti interne mai chiamati."""
    from searchjob.jobs import search, webpolicy

    asked: list[str] = []
    codes = {"https://azienda-finta.it/403": 403, "https://azienda-finta.it/404": 404,
             "https://azienda-finta.it/429": 429}

    def fake_get(client, url, **kwargs):  # type: ignore[no-untyped-def]
        asked.append(url)
        return httpx.Response(codes[url], request=httpx.Request("GET", url))

    monkeypatch.setattr(webpolicy, "safe_get", fake_get)
    monkeypatch.setattr(search.jsonld.limiter, "wait", lambda url: None)
    assert [qa.link_alive(u) for u in codes] == [True, False, True]
    asked.clear()
    assert qa.link_alive("https://www.linkedin.com/jobs/view/1") is True  # mai letto: resta da confermare all'utente
    assert qa.link_alive("http://192.168.1.1/annuncio") is True
    assert qa.link_alive("http://[abc") is True  # link malformato: non blocca e non va in errore
    assert asked == []


def test_email_send_marked_in_progress_before_sending(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """B2: l'evento «invio_in_corso» è già salvato quando parte l'email."""
    db = env["db"]
    _account(db, env["profile"].owner_id)
    seen: list[bool] = []

    class _Spy(FakeMailer):
        def send(self, account, password, to, subject, body, attachments) -> None:  # type: ignore[no-untyped-def]
            with Session(db.get_bind()) as other:
                app = other.exec(select(Application).where(Application.job_id == env["job"].id)).one()
                seen.append(other.exec(select(ApplicationEvent).where(
                    ApplicationEvent.application_id == app.id,
                    ApplicationEvent.kind == "invio_in_corso")).first() is not None)
            super().send(account, password, to, subject, body, attachments)

    monkeypatch.setattr(qa.mailer_mod, "mailer", _Spy())
    assert apply_and_send(db, env["profile"], env["job"].id).status == "inviata" and seen == [True]


def test_error_after_send_never_resends(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """B2: un errore dopo l'invio (rubrica, registro) non permette una seconda candidatura."""
    from searchjob.contacts import ingest

    db = env["db"]
    _account(db, env["profile"].owner_id)
    monkeypatch.setattr(ingest, "record_sent", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("rubrica")))
    assert apply_and_send(db, env["profile"], env["job"].id).status == "inviata"
    for resend in (False, True):
        apply_and_send(db, env["profile"], env["job"].id, resend=resend)
    assert len(env["mail"].sent) == 1


def test_failed_letter_leaves_no_orphan_cv(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """La lettera si scrive prima del PDF del CV: se fallisce, nessun CV né documento restano orfani."""
    from searchjob.cv import FidelityError
    from searchjob.cv.fidelity import Violation
    from searchjob.cv.models import GeneratedCV
    from searchjob.documents.models import Document

    def unfaithful(*_a, **_k):  # type: ignore[no-untyped-def]
        raise FidelityError([Violation("numero", "30 anni di esperienza")])

    db = env["db"]
    _account(db, env["profile"].owner_id)
    monkeypatch.setattr(qa, "write_letter", unfaithful)
    app = apply_and_send(db, env["profile"], env["job"].id)
    assert app.status == "serve_intervento" and "fedeltà" in (app.reason or "") and env["mail"].sent == []
    assert db.exec(select(GeneratedCV).where(GeneratedCV.profile_id == env["profile"].id)).first() is None
    assert db.exec(select(Document).where(Document.profile_id == env["profile"].id)).first() is None


def _preview_of(env):  # type: ignore[no-untyped-def]
    """Primo clic: la candidatura resta in «anteprima», con il materiale salvato e nessuna email partita."""
    app = qa.quick_apply(env["db"], env["profile"], env["job"].id)
    shown = preview.latest(env["db"], app)
    assert app.status == "anteprima" and shown is not None and env["mail"].sent == []
    return app, shown


def test_failed_send_keeps_the_preview_and_its_reason(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """C0c: SMTP giù o cassaforte chiusa all'invio: si torna all'anteprima col motivo, la stessa si invia dopo."""
    db = env["db"]
    _account(db, env["profile"].owner_id)
    app, shown = _preview_of(env)
    monkeypatch.setattr(qa.mailer_mod, "mailer", FakeMailer(fail=OSError("server giù")))
    failed = send_preview(db, env["profile"], app, shown.id, user_email="u")
    assert failed.status == "anteprima" and "non riuscito" in (failed.reason or "") and failed.sent_at is None
    vault.lock()
    locked = send_preview(db, env["profile"], failed, shown.id, user_email="u")
    assert locked.status == "anteprima" and "cassaforte" in (locked.reason or "")
    vault.unlock("password-test")
    monkeypatch.setattr(qa.mailer_mod, "mailer", env["mail"])
    sent = send_preview(db, env["profile"], locked, shown.id, user_email="u")
    assert sent.status == "inviata" and sent.reason is None
    assert [(m["subject"], m["body"]) for m in env["mail"].sent] == [(shown.subject, shown.body)]


def test_send_without_a_pending_preview_never_sends(env) -> None:  # type: ignore[no-untyped-def]
    """C0c: «Conferma» su una candidatura ferma (serve intervento) non invia, anche con l'id giusto."""
    from searchjob.applications.send import NothingToSend

    db = env["db"]
    _account(db, env["profile"].owner_id)
    app, shown = _preview_of(env)
    app.status, app.reason = "serve_intervento", "L'azienda chiede documenti o informazioni: rispondi tu"
    db.add(app)
    db.commit()
    with pytest.raises(NothingToSend):
        send_preview(db, env["profile"], app, shown.id, user_email="u")
    assert env["mail"].sent == [] and db.get(Application, app.id).status == "serve_intervento"  # type: ignore[union-attr]


def test_daily_cap_checked_again_when_sending(env) -> None:  # type: ignore[no-untyped-def]
    """C0c: un'anteprima preparata ieri non scavalca il tetto giornaliero di oggi."""
    db = env["db"]
    _account(db, env["profile"].owner_id)
    app, shown = _preview_of(env)
    other = Job(profile_id=env["profile"].id, status="pronto", data={"title": "Altro"})
    db.add(other)
    db.commit()
    db.add(Application(profile_id=env["profile"].id, job_id=other.id, status="inviata", sent_at=datetime.now(UTC)))
    db.commit()
    update_settings(db, {"daily_apply_cap": 1})
    try:
        held = send_preview(db, env["profile"], app, shown.id, user_email="u")
    finally:
        update_settings(db, {"daily_apply_cap": None})
    assert held.status == "anteprima" and "Limite giornaliero" in (held.reason or "") and env["mail"].sent == []
    assert held.stop_code == "limite"  # resta in anteprima, ma il motivo conta in «Andamento»


def test_identity_documents_shown_in_the_preview_then_attached(env) -> None:  # type: ignore[no-untyped-def]
    """C0c e spec §8.3: i documenti d'identità scelti compaiono negli allegati dell'anteprima e partono solo con
    «Conferma»; un id che non è un documento d'identità del profilo non entra mai."""
    from searchjob.core.files import save_file
    from searchjob.documents.models import Document

    db = env["db"]
    _account(db, env["profile"].owner_id)
    job = env["job"]
    job.raw_text = "Carrellista. Allegare copia della carta d'identità e CV a hr@azienda.it"
    db.add(job)
    db.commit()
    assert qa.quick_apply(db, env["profile"], job.id).status == "serve_intervento"
    path = save_file("documenti/finto-id.pdf", b"%PDF-1.4 carta finta", encrypted=True)
    doc = Document(profile_id=env["profile"].id, sha256=uuid.uuid4().hex, original_name="carta-finta.pdf", archive_name="Carta_Finta.pdf",
                   storage_path=path, category="identita", mime="application/pdf")
    db.add(doc)
    db.commit()
    app = qa.quick_apply(db, env["profile"], job.id, confirmed=True, identity_document_ids=[doc.id, uuid.uuid4()])
    shown = preview.latest(db, app)
    assert app.status == "anteprima" and shown is not None and shown.attachments[1:] == ["Carta_Finta.pdf"]
    assert env["mail"].sent == []
    sent = send_preview(db, env["profile"], app, shown.id, user_email="u")
    assert sent.status == "inviata" and env["mail"].sent[0]["attachments"] == shown.attachments


def test_audit_candidatura_email_senza_indirizzo_email(env) -> None:  # type: ignore[no-untyped-def]
    """R9c2-1: nell'audit non resta l'email dell'utente, ma «Amministratore» (come `connector_setup`)."""
    _account(env["db"], env["profile"].owner_id)
    app = apply_and_send(env["db"], env["profile"], env["job"].id, user_email="admin@example.com")
    assert app.status == "inviata", app.reason
    entry = env["db"].exec(select(Audit).where(Audit.what == "candidatura_email")).first()
    assert entry is not None and entry.who == "Amministratore" and "@" not in entry.who


def test_cv_copy_failure_never_cancels_or_repeats_the_send(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.applications import snapshot

    _account(env["db"], env["profile"].owner_id)

    def broken(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise OSError("disco pieno")

    monkeypatch.setattr(snapshot, "save_file", broken)
    app = apply_and_send(env["db"], env["profile"], env["job"].id, user_email="admin@example.com")
    assert app.status == "inviata" and app.sent_at is not None
    assert len(env["mail"].sent) == 1
    assert app.cv_snapshot is None
