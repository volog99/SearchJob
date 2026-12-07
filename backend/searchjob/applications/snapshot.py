"""CV come inviato e copia congelata dell'annuncio (R10a, F26): restano sulla candidatura anche se poi il sito
toglie l'annuncio o il CV viene rifatto. Il CV sta in un file cifrato (`core.files`), mai in chiaro nel database."""

from typing import Any

from searchjob.applications.models import Application
from searchjob.core.files import read_file, save_file
from searchjob.jobs.models import Job


def posting_copy(app: Application, job: Job | None) -> dict[str, Any]:
    """Titolo, azienda, testo e requisiti dell'annuncio, con la data della copia."""
    data = (job.data if job else None) or {}
    return {"title": data.get("title"), "company": data.get("company"), "url": job.url if job else None,
            "text": (data.get("description") or "").strip() or None,
            "requirements": [str(r) for r in data.get("requirements") or []],
            "saved_at": app.sent_at.isoformat() if app.sent_at else None}


def freeze(app: Application, job: Job | None, cv_pdf: bytes | None) -> None:
    """Da chiamare all'invio, prima del commit. Un invio ripetuto non sovrascrive la copia già fatta."""
    if app.job_snapshot is None:
        app.job_snapshot = posting_copy(app, job)
    if cv_pdf and app.cv_snapshot is None:
        app.cv_snapshot = save_file(f"cv_inviati/{app.id}/CV.pdf", cv_pdf, encrypted=True)


def read_cv(app: Application) -> bytes | None:
    """Il CV inviato, o None se non è stato salvato (candidature più vecchie o fatte fuori)."""
    return read_file(app.cv_snapshot) if app.cv_snapshot else None
