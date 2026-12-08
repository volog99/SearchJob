import uuid
from datetime import UTC, date, datetime
from typing import Literal
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, EmailStr, Field, field_validator
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications import (
    active_time,
    followup,
    mail_accounts,
    mail_check,
    outside,
)
from searchjob.applications import interview as _interview  # noqa: F401  (registra interview.prep)
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import preview as preview_mod
from searchjob.applications import snapshot as snapshot_mod
from searchjob.applications.export import export_applications
from searchjob.applications.forms import run as _form_run  # noqa: F401  (registra application.form)
from searchjob.applications.forms.fields import preview_values
from searchjob.applications.ics import interview_ics
from searchjob.applications.models import (
    Application,
    ApplicationEvent,
    InterviewPrep,
    MailAccount,
)
from searchjob.applications.quick_apply import quick_apply
from searchjob.applications.send import NothingToSend, send_preview
from searchjob.core import tasks
from searchjob.core.files import read_file
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs.models import Job
from searchjob.mail import replies as _replies  # noqa: F401  (lettura periodica delle risposte)
from searchjob.models import Message
from searchjob.profiles.models import Profile, get_owned_profile

router = APIRouter(tags=["applications"])


class PreviewFileOut(BaseModel):
    name: str
    kind: str | None  # cv | lettera | identita
    mime: str
    document_id: uuid.UUID | None  # si apre dall'archivio (`/documents/{id}/download`)


class PreviewFieldOut(BaseModel):
    label: str
    value: str


class ApplicationPreviewOut(BaseModel):
    """Ciò che partirà con «Conferma»: si invia proprio questo (`id` va ripetuto nell'invio)."""
    id: uuid.UUID
    channel: str  # email | form
    recipient: str  # indirizzo email o pagina del modulo
    subject: str | None
    body: str  # testo dell'email o lettera del modulo
    attachments: list[str]
    cv_document_id: uuid.UUID | None = None
    files: list[PreviewFileOut] = []  # gli allegati con ruolo e tipo (C0d)
    fields: list[PreviewFieldOut] = []  # modulo web: i dati del profilo che si compilano (C0d)


class ApplicationOut(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    title: str | None
    company: str | None
    recipient: str | None
    channel: str
    status: str
    reason: str | None
    sent_at: datetime | None
    attachments: list[str]
    followup_draft: str | None = None
    followup_sent_at: datetime | None = None
    interview_at: datetime | None = None
    interview_location: str | None = None
    interview_minutes: int | None = None
    interview_kind: str | None = None  # rh | tecnico | inglese | gruppo
    interview_kind_why: str | None = None
    interview_outcome: str | None = None  # bene | cosi_cosi | male
    interview_notes: str | None = None
    note: str | None = None  # «Nota» della candidatura fatta fuori
    location: str | None = None  # luogo dell'annuncio, per «azienda · luogo»
    created_at: datetime | None = None
    status_manual: bool = False
    kind: str = "job"  # job | spontaneous («Spontanea» nell'interfaccia)
    preview: ApplicationPreviewOut | None = None  # solo nello stato «anteprima»
    outcome: str | None = None  # confermata | in_attesa | incerto; vuoto = non tracciato
    sent_by: str | None = None  # capo | da_solo; vuoto = non noto
    has_cv: bool = False  # il CV come inviato è salvato: «Apri il CV»
    self_reported: bool = False  # «Inviata (segnata da te)»: fatta fuori da SearchJob e segnata a mano (C23)


def _preview(session: SessionDep, app: Application) -> ApplicationPreviewOut | None:
    shown = preview_mod.latest(session, app) if app.status == preview_mod.KIND else None
    if shown is None:
        return None
    profile = session.get(Profile, app.profile_id) if shown.channel == "form" else None
    return ApplicationPreviewOut(id=shown.id, channel=shown.channel, recipient=shown.recipient,
                                 subject=shown.subject, body=shown.body, attachments=shown.attachments,
                                 cv_document_id=shown.cv_document_id,
                                 files=[PreviewFileOut(**vars(f)) for f in preview_mod.files(session, shown)],
                                 fields=[PreviewFieldOut(label=k, value=v)
                                         for k, v in (preview_values(profile) if profile else [])])


def _out(session: SessionDep, app: Application) -> ApplicationOut:
    job = session.get(Job, app.job_id)
    data = job.data if job else {}
    return ApplicationOut(preview=_preview(session, app),id=app.id, job_id=app.job_id, title=data.get("title"), company=data.get("company"),
                          recipient=data.get("apply_email"),
                          channel=app.channel, status=app.status, reason=app.reason, sent_at=app.sent_at,
                          attachments=app.attachments, followup_draft=app.followup_draft,
                          followup_sent_at=app.followup_sent_at, interview_at=app.interview_at,
                          interview_location=app.interview_location, interview_minutes=app.interview_minutes, status_manual=app.status_manual,
                          interview_kind=app.interview_kind, interview_kind_why=app.interview_kind_why,
                          interview_outcome=app.interview_outcome, interview_notes=app.interview_notes,
                          note=app.note, created_at=app.created_at,
                          location=data.get("comune") or data.get("location"),
                          kind=app.kind, outcome=app.outcome, sent_by=app.sent_by, has_cv=bool(app.cv_snapshot), self_reported=outside.is_outside(app))


@router.post("/profiles/{profile_id}/jobs/{job_id}/apply", response_model=ApplicationOut)
def apply(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return _out(session, quick_apply(session, profile, job_id, user_email=user.email))
    except LookupError:
        raise HTTPException(404, "Annuncio non trovato")


class ConfirmIn(BaseModel):
    accept_risk: bool = False
    identity_document_ids: list[uuid.UUID] = []
    resend: bool = False  # «non è arrivata»: l'utente ha controllato e chiede un nuovo invio


@router.post("/applications/{application_id}/confirm", response_model=ApplicationOut)
def confirm(application_id: uuid.UUID, body: ConfirmIn, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    app = session.get(Application, application_id)
    if app is None:
        raise HTTPException(404, "Candidatura non trovata")
    profile = get_owned_profile(session, user, app.profile_id)
    return _out(session, quick_apply(session, profile, app.job_id, user_email=user.email,
                                     accept_risk=body.accept_risk, identity_document_ids=body.identity_document_ids,
                                     confirmed=True, resend=body.resend))


class SendPreviewIn(BaseModel):
    preview_id: uuid.UUID  # l'anteprima mostrata nella finestra: si invia solo questa


@router.post("/applications/{application_id}/send", response_model=ApplicationOut)
def send(application_id: uuid.UUID, body: SendPreviewIn, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    """«Conferma»: l'unico passo che invia l'anteprima di «Candidatura veloce» (email o modulo in «manuale»)."""
    app = _owned_app(session, user, application_id)
    profile = get_owned_profile(session, user, app.profile_id)
    try:
        return _out(session, send_preview(session, profile, app, body.preview_id, user_email=user.email))
    except NothingToSend as exc:
        raise HTTPException(409, str(exc)) from None


class EditPreviewIn(BaseModel):
    preview_id: uuid.UUID  # l'anteprima che l'utente stava leggendo
    subject: str | None = Field(default=None, max_length=300)
    body: str = Field(max_length=20000)


@router.put("/applications/{application_id}/preview", response_model=ApplicationOut)
def edit_preview(application_id: uuid.UUID, body: EditPreviewIn, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    """Titolo e lettera modificabili prima di «Conferma» (C22): salva un'anteprima nuova, che «Conferma» deve citare."""
    app = _owned_app(session, user, application_id)
    shown = preview_mod.latest(session, app) if app.status == preview_mod.KIND else None
    if shown is None or app.sent_at is not None:
        raise HTTPException(409, "Questa candidatura non ha un'anteprima da modificare")
    if shown.id != body.preview_id:
        raise HTTPException(409, "L'anteprima è cambiata: riaprila e controllala")
    if shown.channel != "email":
        raise HTTPException(409, "La lettera del modulo si prepara sul sito: qui si modifica solo l'email")
    if not body.body.strip():
        raise HTTPException(422, "La lettera non può essere vuota")
    preview_mod.edit(session, app, (body.subject or "").strip() or shown.subject, body.body.strip())
    session.refresh(app)
    return _out(session, app)


@router.delete("/applications/{application_id}", response_model=Message)
def delete_draft(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    """«Elimina bozza» (C25): solo una candidatura mai partita e non in corso; l'annuncio resta."""
    app = _owned_app(session, user, application_id)
    if app.sent_at is not None or app.status not in outside.DRAFT_STATUSES:
        raise HTTPException(409, "Si elimina solo una bozza: questa candidatura è già partita o è in corso")
    session.delete(app)
    session.commit()
    return Message(message="Bozza eliminata")


class OutsideIn(BaseModel):
    title: str = Field(default="", max_length=300)
    company: str = Field(default="", max_length=300)
    channel: Literal["passaparola", "agenzia", "di_persona", "telefono", "email", "sito"]
    day: date = Field(ge=date(2015, 1, 1))  # una data più vecchia è quasi certamente un errore di battitura
    url: str | None = Field(default=None, max_length=1000)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("url")
    @classmethod
    def _web_link(cls, value: str | None) -> str | None:
        """Solo un link web: `javascript:` o `file:` finirebbero in un collegamento cliccabile nell'elenco."""
        value = (value or "").strip()
        if value and urlsplit(value).scheme.lower() not in ("http", "https"):
            raise ValueError("Il link deve cominciare con http:// o https://")
        return value or None


@router.post("/profiles/{profile_id}/applications/outside", response_model=ApplicationOut)
def add_outside(profile_id: uuid.UUID, body: OutsideIn, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    """«Candidatura fatta fuori» (§3.6): la segni tu, con canale e data; entra nelle Candidature e nel Registro."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        app = outside.record(session, profile, title=body.title, company=body.company, channel=body.channel,
                             day=body.day, url=body.url, note=body.note)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return _out(session, app)


@router.get("/profiles/{profile_id}/applications", response_model=list[ApplicationOut])
def list_applications(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[ApplicationOut]:
    profile = get_owned_profile(session, user, profile_id)
    apps = session.exec(select(Application).where(Application.profile_id == profile.id)
                        .order_by(Application.created_at.desc())).all()  # type: ignore[attr-defined]
    return [_out(session, a) for a in apps]


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/profiles/{profile_id}/applications/export", response_class=Response,
            responses={200: {"content": {"text/csv": {}, XLSX: {}}}})
def export_applications_file(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                             fmt: Literal["xlsx", "csv"] = "xlsx") -> Response:
    """Tutte le candidature del profilo, con voto, canale, variante ed esito."""
    profile = get_owned_profile(session, user, profile_id)
    return Response(export_applications(session, profile, fmt),
                    media_type="text/csv; charset=utf-8" if fmt == "csv" else XLSX,
                    headers={"Content-Disposition": f'attachment; filename="candidature.{fmt}"'})


class MailIn(BaseModel):
    address: EmailStr
    smtp_host: str
    smtp_port: int = 587
    security: Literal["starttls", "ssl", "none"] = "starttls"
    username: str | None = None
    password: str
    imap_host: str | None = None
    imap_port: int = 993
    alerts_folder: str = "Annunci"


@router.get("/settings/mail", response_model=list[MailAccount])
def list_mail(session: SessionDep, user: CurrentUser) -> list[MailAccount]:
    return list(session.exec(select(MailAccount).where(MailAccount.owner_id == user.id)).all())


@router.put("/settings/mail", response_model=MailAccount)
def put_mail(body: MailIn, session: SessionDep, user: CurrentUser) -> MailAccount:
    try:
        return mail_accounts.save_account(session, user.id, body.model_dump(exclude={"password"}),
                                          mail_check.clean_password(body.password, body.smtp_host))
    except mail_accounts.AccountTaken:
        raise HTTPException(409, "Questo indirizzo è già configurato da un altro utente") from None
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per salvare la password") from None


@router.delete("/settings/mail/{address}", response_model=Message)
def delete_mail(address: str, session: SessionDep, user: CurrentUser) -> Message:
    account = session.get(MailAccount, address)
    if account is None or account.owner_id != user.id:
        raise HTTPException(404, "Account non trovato")
    session.delete(account)
    session.commit()
    vault.delete_secret(f"smtp:{address}")
    return Message(message="Posta scollegata")


class MailCheckOut(BaseModel):
    ok: bool
    smtp_ok: bool
    imap_ok: bool
    message: str


@router.post("/settings/mail/{address}/verify", response_model=MailCheckOut)
def verify_mail(address: str, session: SessionDep, user: CurrentUser) -> MailCheckOut:
    """«Verifica di nuovo»: invio e lettura dell'account salvato, con il motivo in italiano se qualcosa non va."""
    account = session.get(MailAccount, address)
    if account is None or account.owner_id != user.id:
        raise HTTPException(404, "Account non trovato")
    try:
        password = vault.get_secret(f"smtp:{address}") or ""
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte") from None
    result = mail_check.check_account(account, password)
    return MailCheckOut(**result.__dict__)


@router.post("/settings/mail/{address}/test", response_model=Message)
def test_mail(address: str, session: SessionDep, user: CurrentUser) -> Message:
    account = session.get(MailAccount, address)
    if account is None or account.owner_id != user.id:
        raise HTTPException(404, "Account non trovato")
    try:
        password = vault.get_secret(f"smtp:{address}") or ""
        mailer_mod.mailer.send(account, password, address, "SearchJob: email di prova",
                               "Se leggi questo messaggio, l'invio delle candidature funziona.", [])
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte")
    except Exception as exc:
        raise HTTPException(400, f"Invio non riuscito: {exc}")
    return Message(message="Email di prova inviata")


class StatusIn(BaseModel):
    status: Literal["inviata", "risposta", "colloquio", "offerta", "rifiutata", "ritirata"]


@router.put("/applications/{application_id}/status", response_model=ApplicationOut)
def set_status(application_id: uuid.UUID, body: StatusIn, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    """Correzione a mano (spec §8.5): da qui in poi le risposte lette non cambiano più lo stato."""
    app = session.get(Application, application_id)
    if app is None:
        raise HTTPException(404, "Candidatura non trovata")
    get_owned_profile(session, user, app.profile_id)
    app.status, app.status_manual, app.updated_at = body.status, True, datetime.now(UTC)
    if body.status == "inviata" and app.sent_at is None:  # inviata a mano (es. dal portale): valgono sollecito e risposte
        app.sent_at = app.updated_at
    if body.status == "inviata" and app.sent_by is None:  # segnata inviata a mano: l'ha mandata il capo
        app.sent_by = "capo"
    session.add(ApplicationEvent(application_id=app.id, kind="stato_manuale", detail=body.status))
    session.add(app)
    session.commit()
    session.refresh(app)
    return _out(session, app)


class FollowupIn(BaseModel):
    text: str | None = None  # bozza modificata dall'utente


@router.post("/applications/{application_id}/followup/send", response_model=ApplicationOut)
def send_followup_route(application_id: uuid.UUID, body: FollowupIn, session: SessionDep,
                        user: CurrentUser) -> ApplicationOut:
    app = session.get(Application, application_id)
    if app is None:
        raise HTTPException(404, "Candidatura non trovata")
    get_owned_profile(session, user, app.profile_id)
    try:
        return _out(session, followup.send_followup(session, app, body.text))
    except followup.FollowupError as exc:
        raise HTTPException(exc.status, str(exc)) from None


class InterviewIn(BaseModel):
    interview_at: AwareDatetime  # senza fuso: 422, non 500
    location: str | None = Field(default=None, max_length=300)
    minutes: int | None = Field(default=None, ge=5, le=600)  # durata, facoltativa


@router.put("/applications/{application_id}/interview", response_model=ApplicationOut)
def set_interview(application_id: uuid.UUID, body: InterviewIn, session: SessionDep, user: CurrentUser) -> ApplicationOut:
    app = _owned_app(session, user, application_id)
    app.interview_at, app.interview_location = body.interview_at, body.location
    app.interview_minutes = body.minutes
    if app.status in ("inviata", "risposta"):
        app.status = "colloquio"
    session.add(ApplicationEvent(application_id=app.id, kind="colloquio_fissato", detail=body.interview_at.isoformat()))
    session.add(app)
    session.commit()
    session.refresh(app)
    return _out(session, app)


class InterviewDetailsIn(BaseModel):
    kind: Literal["rh", "tecnico", "inglese", "gruppo"] | None = None
    kind_why: str | None = Field(default=None, max_length=300)
    outcome: Literal["bene", "cosi_cosi", "male"] | None = None
    notes: str | None = Field(default=None, max_length=4000)


@router.put("/applications/{application_id}/interview/details", response_model=ApplicationOut)
def set_interview_details(application_id: uuid.UUID, body: InterviewDetailsIn, session: SessionDep,
                          user: CurrentUser) -> ApplicationOut:
    """Tipo ed esito del colloquio (F31): si aggiornano solo i campi inviati; un campo inviato vuoto lo cancella."""
    app = _owned_app(session, user, application_id)
    sent = body.model_fields_set
    clean = lambda v: (v or "").strip() or None  # noqa: E731
    if "kind" in sent:
        app.interview_kind = body.kind
        if not body.kind:
            app.interview_kind_why = None
    if "kind_why" in sent and app.interview_kind:
        app.interview_kind_why = clean(body.kind_why)
    changed = "outcome" in sent and body.outcome != app.interview_outcome
    if "outcome" in sent:
        app.interview_outcome = body.outcome
    if "notes" in sent:
        app.interview_notes = clean(body.notes)
    if changed and body.outcome:  # il Registro delle attività legge questo evento e il campo
        session.add(ApplicationEvent(application_id=app.id, kind="esito_colloquio", detail=body.outcome))
    app.updated_at = datetime.now(UTC)
    session.add(app)
    session.commit()
    session.refresh(app)
    return _out(session, app)


@router.get("/applications/{application_id}/interview.ics")
def interview_calendar(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    app = _owned_app(session, user, application_id)
    if app.interview_at is None:
        raise HTTPException(404, "Data del colloquio non ancora indicata")
    job = session.get(Job, app.job_id)
    data = job.data if job else {}
    title = f"Colloquio: {data.get('title') or 'candidatura'}" + (f" — {data['company']}" if data.get("company") else "")
    body = interview_ics(app.id, title, app.interview_at, location=app.interview_location,
                         description="Preparazione in SearchJob → Candidature")
    name = quote(f"Colloquio_{data.get('company') or 'azienda'}.ics")
    return Response(body, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})


def _owned_app(session: SessionDep, user: CurrentUser, application_id: uuid.UUID) -> Application:
    app = session.get(Application, application_id)
    if app is None:
        raise HTTPException(404, "Candidatura non trovata")
    get_owned_profile(session, user, app.profile_id)
    return app


class ActiveTimeIn(BaseModel):
    profile_id: uuid.UUID  # il profilo attivo in pagina
    seconds: int = Field(ge=0)


@router.post("/applications/{application_id}/active-time", status_code=204)
def add_active_time(application_id: uuid.UUID, body: ActiveTimeIn, session: SessionDep, user: CurrentUser) -> None:
    app = _owned_app(session, user, application_id)
    if app.profile_id != body.profile_id:
        raise HTTPException(404, "Candidatura non trovata")
    active_time.add(session, app, body.seconds)


@router.post("/applications/{application_id}/interview/prep", response_model=tasks.Task)
def request_interview_prep(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> tasks.Task:
    app = _owned_app(session, user, application_id)
    return tasks.submit("interview.prep", {"application_id": str(app.id)})


@router.get("/applications/{application_id}/interview/prep", response_model=InterviewPrep | None)
def read_interview_prep(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> InterviewPrep | None:
    app = _owned_app(session, user, application_id)
    return session.get(InterviewPrep, app.id)


class EventOut(BaseModel):
    id: uuid.UUID
    kind: str
    detail: str | None
    screenshot: bool
    created_at: datetime


@router.get("/applications/{application_id}/events", response_model=list[EventOut])
def list_events(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[EventOut]:
    app = _owned_app(session, user, application_id)
    events = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                         ApplicationEvent.kind != active_time.EVENT)
                          .order_by(ApplicationEvent.created_at)).all()  # type: ignore[arg-type]
    return [EventOut(id=e.id, kind=e.kind, detail=None if e.kind == preview_mod.EVENT else e.detail,  # JSON interno
                     screenshot=bool(e.screenshot), created_at=e.created_at)
            for e in events]


class PostingOut(BaseModel):
    title: str | None
    company: str | None
    url: str | None
    text: str | None
    requirements: list[str]
    saved_at: datetime | None
    frozen: bool = False  # copia fatta all'invio: non cambia più, anche se l'annuncio viene riletto


@router.get("/applications/{application_id}/posting", response_model=PostingOut)
def read_posting(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> PostingOut:
    """F26: la copia dell'annuncio come SearchJob l'ha salvata (testo e requisiti), anche se il sito poi lo toglie.
    Dopo l'invio è la copia congelata (R10a); prima, l'annuncio com'è ora."""
    app = _owned_app(session, user, application_id)
    if app.job_snapshot:
        snap = app.job_snapshot
        return PostingOut(title=snap.get("title"), company=snap.get("company"), url=snap.get("url"),
                          text=snap.get("text"), requirements=[str(r) for r in snap.get("requirements") or []],
                          saved_at=app.sent_at or app.created_at, frozen=True)
    job = session.get(Job, app.job_id)
    data = (job.data if job else None) or {}
    return PostingOut(title=data.get("title"), company=data.get("company"), url=job.url if job else None,
                      text=(data.get("description") or "").strip() or None,
                      requirements=[str(r) for r in data.get("requirements") or []], saved_at=app.created_at)


@router.get("/applications/{application_id}/cv")
def read_sent_cv(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    """R10a: il CV com'è partito con la candidatura («Apri il CV»), non quello di oggi."""
    app = _owned_app(session, user, application_id)
    if not app.cv_snapshot:
        raise HTTPException(404, "Il CV inviato non è stato salvato per questa candidatura")
    try:
        data = snapshot_mod.read_cv(app)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per aprire il CV") from None
    except FileNotFoundError:
        raise HTTPException(404, "Il file del CV inviato non c'è più") from None
    return Response(data, media_type="application/pdf",
                    headers={"Cache-Control": "no-store", "Content-Disposition": 'inline; filename="CV.pdf"'})


@router.get("/application-events/{event_id}/screenshot")
def event_screenshot(event_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    event = session.get(ApplicationEvent, event_id)
    if event is None or not event.screenshot:
        raise HTTPException(404, "Screenshot non trovato")
    _owned_app(session, user, event.application_id)
    try:
        data = read_file(event.screenshot)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per vedere lo screenshot") from None
    return Response(data, media_type="image/png", headers={"Cache-Control": "no-store"})
