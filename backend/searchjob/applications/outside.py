"""Candidature fatte fuori da SearchJob (spec ridisegno §3.6, F27) e bozze eliminabili (F19).

Passaparola, agenzia, di persona, telefono, email, sito: l'utente le segna con canale e data. Restano «Inviata
(segnata da te)» (C23) e entrano nel Registro CPI. Il canale si salva come `fuori:<canale>`, così non si confonde con
l'email o il modulo che SearchJob invia da sé (e nessun invio, sollecito o lettura posta le prende per sue)."""

from datetime import UTC, date, datetime, time

from sqlmodel import Session

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import clock
from searchjob.jobs.models import Job, JobPosting
from searchjob.profiles.models import Profile

PREFIX = "fuori:"
SOURCE = "fuori"  # `Job.source`: non è un annuncio da valutare, non compare tra gli Annunci
LABELS = {"passaparola": "passaparola", "agenzia": "agenzia", "di_persona": "di persona", "telefono": "telefono",
          "email": "email", "sito": "sito"}
# Una bozza è una candidatura mai partita e ferma: l'anteprima da confermare, il materiale pronto o il blocco con
# un motivo. «preparazione» e «in_compilazione» sono in corso: li tocca un altro processo.
DRAFT_STATUSES = ("anteprima", "pronta", "serve_intervento")


def is_outside(app: Application) -> bool:
    return app.channel.startswith(PREFIX)


def channel_label(channel: str) -> str | None:
    """Nome italiano del canale di una candidatura fatta fuori; None per le altre."""
    return LABELS.get(channel[len(PREFIX):], channel[len(PREFIX):]) if channel.startswith(PREFIX) else None


def record(session: Session, profile: Profile, *, title: str, company: str, channel: str, day: date,
           url: str | None = None, note: str | None = None) -> Application:
    """Salva l'annuncio (senza valutazione) e la candidatura «inviata» con la data indicata."""
    title, company = title.strip(), company.strip()
    if not (title or company):
        raise ValueError("Scrivi almeno il ruolo o l'azienda")
    if channel not in LABELS:
        raise ValueError("Canale non riconosciuto")
    if day > clock.today_rome():
        raise ValueError("La data non può essere nel futuro")
    posting = JobPosting(title=title or None, company=company or None, url=url or None)
    job = Job(profile_id=profile.id, source=SOURCE, url=url or None, data=posting.model_dump(), status="pronto")
    session.add(job)
    session.flush()
    sent = datetime.combine(day, time(12, 0), tzinfo=UTC)
    app = Application(profile_id=profile.id, job_id=job.id, status="inviata", channel=PREFIX + channel, sent_at=sent,
                      updated_at=sent, status_manual=True, sent_by="capo",
                      note=(note or "").strip() or None)
    session.add(app)
    session.flush()
    session.add(ApplicationEvent(application_id=app.id, kind="segnata_da_te",
                                 detail=f"Fatta fuori da SearchJob ({LABELS[channel]}), segnata da te"))
    session.commit()
    session.refresh(app)
    return app
