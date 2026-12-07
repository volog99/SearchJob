"""Contratto delle fermate con codice (spec funzioni prima del collaudo §2.9, «Andamento»)."""

import ast
import typing
import uuid
from pathlib import Path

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
    """Elenco dello spec «Funzioni utili prima del collaudo» §2.9 (16 codici più `altro`), con «azienda esclusa»
    (piano dell'invio, punto a)."""
    assert stops.STOP_CODES == ("captcha", "accesso", "domanda_senza_risposta", "azienda_preferita", "selezionatore",
                                "esito_incerto", "truffa", "fedelta", "limite", "senza_canale", "portale_bloccato",
                                "cassaforte", "ai_non_disponibile", "annuncio_sparito", "documento_identita",
                                "azienda_esclusa", "errore", "altro")
    assert typing.get_args(stops.StopCode) == stops.STOP_CODES
    assert typing.get_args(stops.SentBy) == ("capo", "da_solo")


def test_stop_hands_the_application_to_the_boss(db: Session) -> None:
    app = _app(db)
    got = stops.stop(db, app, "captcha", "Il modulo ha un CAPTCHA: completalo tu")
    assert (got.status, got.reason, got.sent_at) == ("serve_intervento", "Il modulo ha un CAPTCHA: completalo tu", None)
    assert got.stop_code == "captcha"  # salvato: «Andamento» conta le fermate per motivo
    kinds = db.exec(select(ApplicationEvent.kind).where(ApplicationEvent.application_id == app.id)).all()
    assert "serve_intervento" in kinds


def test_preferred_company_stays_ready_and_is_not_an_error(db: Session) -> None:
    app = _app(db)
    got = stops.stop(db, app, "azienda_preferita", "Azienda preferita: serve la tua conferma")
    assert (got.status, got.sent_at, got.stop_code) == ("pronta", None, "azienda_preferita")  # §6.6: non un errore
    kinds = db.exec(select(ApplicationEvent.kind).where(ApplicationEvent.application_id == app.id)).all()
    assert "serve_intervento" not in kinds


def test_unknown_code_is_refused_before_writing(db: Session) -> None:
    app = _app(db)
    with pytest.raises(ValueError):
        stops.stop(db, app, "boh", "motivo")  # type: ignore[arg-type]
    db.refresh(app)
    assert app.status == "in_compilazione"


def test_new_columns_are_empty_on_an_old_application(db: Session) -> None:
    """Candidature di prima: chi ha inviato «non noto», nessun codice, zero secondi del capo."""
    app = _app(db)
    db.refresh(app)
    assert (app.sent_by, app.stop_code, app.capo_seconds) == (None, None, 0)


SENDERS = ("quick_apply.py", "send.py", "forms/run.py")


def _calls(name: str) -> list[ast.Call]:
    tree = ast.parse((Path(stops.__file__).parent / name).read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call)]


def _callee(call: ast.Call) -> str:
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


@pytest.mark.parametrize("name", SENDERS)
def test_every_stop_of_today_has_a_code_other_than_altro(name: str) -> None:
    """Spec funzioni §2.9: nessuna fermata a testo libero (`_stop`, `_set(..., "serve_intervento", ...)`) e nessun
    motivo di oggi in `altro`, che resta per le fermate nuove senza un codice adatto (deriva della ricetta, I4b)."""
    for call in _calls(name):
        callee, args = _callee(call), [a.value for a in call.args if isinstance(a, ast.Constant)]
        assert callee != "_stop", f"{name}:{call.lineno}: fermata senza codice"
        assert not (callee == "_set" and "serve_intervento" in args), f"{name}:{call.lineno}: fermata senza codice"
        if callee == "stop":
            assert "altro" not in args, f"{name}:{call.lineno}: motivo di oggi in «altro»"
