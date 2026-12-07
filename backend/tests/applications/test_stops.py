"""Contratto delle fermate con codice (spec funzioni prima del collaudo §2.9, «Andamento»)."""

import typing
import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications import stops
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile


def _app(db: Session) -> Application:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Fermate {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.flush()
    job = Job(profile_id=p.id, status="pronto", data={})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id, channel="form", status="in_compilazione")
    db.add(app)
    db.commit()
    return app


def test_stop_codes_are_the_ones_of_the_spec() -> None:
    """Elenco dello spec «Funzioni utili prima del collaudo» §2.9 (16 codici più `altro`)."""
    assert stops.STOP_CODES == ("captcha", "accesso", "domanda_senza_risposta", "azienda_preferita", "selezionatore",
                                "esito_incerto", "truffa", "fedelta", "limite", "senza_canale", "portale_bloccato",
                                "cassaforte", "ai_non_disponibile", "annuncio_sparito", "documento_identita",
                                "errore", "altro")
    assert typing.get_args(stops.StopCode) == stops.STOP_CODES
    assert typing.get_args(stops.SentBy) == ("capo", "da_solo")


def test_stop_hands_the_application_to_the_boss(db: Session) -> None:
    app = _app(db)
    got = stops.stop(db, app, "captcha", "Il modulo ha un CAPTCHA: completalo tu")
    assert (got.status, got.reason, got.sent_at) == ("serve_intervento", "Il modulo ha un CAPTCHA: completalo tu", None)
    kinds = db.exec(select(ApplicationEvent.kind).where(ApplicationEvent.application_id == app.id)).all()
    assert "serve_intervento" in kinds


def test_preferred_company_stays_ready_and_is_not_an_error(db: Session) -> None:
    app = _app(db)
    got = stops.stop(db, app, "azienda_preferita", "Azienda preferita: serve la tua conferma")
    assert (got.status, got.sent_at) == ("pronta", None)  # spec dell'invio §6.6: non è «serve_intervento»
    kinds = db.exec(select(ApplicationEvent.kind).where(ApplicationEvent.application_id == app.id)).all()
    assert "serve_intervento" not in kinds


def test_unknown_code_is_refused_before_writing(db: Session) -> None:
    app = _app(db)
    with pytest.raises(ValueError):
        stops.stop(db, app, "boh", "motivo")  # type: ignore[arg-type]
    db.refresh(app)
    assert app.status == "in_compilazione"
