"""«Impara un sito» (F56): avvio, avanzamento (polling), risposte, anteprima, «Rifai accesso» e «Dimentica credenziali».

Solo il proprietario del profilo (nemmeno l'amministratore): c'è un accesso a un sito di terzi. Nessun cookie né
password esce da qui: lo stato porta solo testi già ripuliti (`site_learning.add_event`)."""

import uuid
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session, col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs import site_learn_run, site_session
from searchjob.jobs import site_learning as sl
from searchjob.jobs.models import Source, clear_off_state
from searchjob.models import Message
from searchjob.profiles.models import Profile

router = APIRouter(tags=["sources"])
NOT_FOUND = "Fonte non trovata"
NOTHING = "Nessun apprendimento in corso per questo sito"


def _own_source(session: Session, user: Any, source_id: uuid.UUID) -> Source:
    source = session.get(Source, source_id)
    profile = session.get(Profile, source.profile_id) if source else None
    if source is None or profile is None or profile.owner_id != user.id:
        raise HTTPException(404, NOT_FOUND)
    return source


def _own_row(session: Session, user: Any, source_id: uuid.UUID) -> sl.SiteLearning:
    _own_source(session, user, source_id)
    row = sl.for_source(session, source_id)
    if row is None:
        raise HTTPException(404, NOTHING)
    return row


def login_page_url(value: str | None) -> str | None:
    """Pagina di accesso scritta dall'utente (avvio e «Correggi a mano»): http(s), con un host e senza credenziali."""
    if not value:
        return None
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("La pagina di accesso deve essere un indirizzo http(s)")
    if parts.username is not None or parts.password is not None:  # https://ditta.it@evil.com apre evil.com
        raise ValueError("L'indirizzo non deve avere nome utente o password prima del sito")
    return value


class LearnStartIn(BaseModel):
    login_url: str | None = Field(default=None, max_length=1000)  # vuoto = sito pubblico, nessun accesso
    confirmed: bool = False  # costo in token già confermato

    _http = field_validator("login_url")(login_page_url)


class LearnEventOut(BaseModel):
    n: int
    at: str
    text: str


class LearnOut(BaseModel):
    source_id: uuid.UUID
    status: str  # avvio | accesso | lettura | in_pausa | anteprima | finita | errore | annullata
    step: str
    question: str | None
    needs_attention: bool  # notifica e numero su Fonti
    window_open: bool  # il lavoro è in corso in questo avvio; se no e non è finito si può riprendere
    can_resume: bool
    captchas: int
    session_saved: bool
    session_expires: datetime | None  # il cookie che scade per primo; vuoto = finché non si chiude la sessione
    captchas_30d: int  # CAPTCHA degli ultimi 30 giorni su questa fonte, dal registro
    events: list[LearnEventOut]
    last_n: int
    preview: list[dict[str, Any]]
    reason: str
    recipe: dict[str, Any] | None  # le istruzioni imparate (selettori, indirizzi): per rivederle e correggerle


def _out(row: sl.SiteLearning, session: Session, after: int = 0) -> LearnOut:
    events = [LearnEventOut(**e) for e in row.events if e["n"] > after]
    alive = site_learn_run.running(row.id)
    return LearnOut(source_id=row.source_id, status=row.status, step=row.step, question=row.question,
                    needs_attention=sl.needs_attention(row), window_open=alive,
                    can_resume=row.status not in sl.FINAL and row.status != "anteprima" and not alive,
                    captchas=row.captchas, session_saved=site_session.has(row.source_id),
                    session_expires=site_session.expires_at(row.source_id),
                    captchas_30d=sl.captchas_last_30_days(session, row.source_id), events=events,
                    last_n=row.events[-1]["n"] if row.events else 0,
                    preview=(row.draft or {}).get("preview", []), reason=(row.draft or {}).get("reason", ""),
                    recipe=(row.draft or {}).get("recipe"))


@router.post("/sources/{source_id}/learn", response_model=LearnOut)
def start_learning(source_id: uuid.UUID, body: LearnStartIn, session: SessionDep, user: CurrentUser) -> LearnOut:
    """Avvia «Impara un sito», o riprende da dove si era fermato (stato salvato)."""
    source = _own_source(session, user, source_id)
    row = sl.for_source(session, source_id)
    if row is None or row.status in sl.FINAL:
        if not (source.config.get("url") or ""):
            raise HTTPException(422, "Questa fonte non ha un indirizzo da imparare")
        if row is not None:
            session.delete(row)
            session.commit()
        row = sl.SiteLearning(source_id=source_id, profile_id=source.profile_id, login_url=body.login_url,
                              login_ok=bool(body.login_url),  # data dall'utente
                              confirmed=body.confirmed, step="accesso")
        sl.add_event(row, "Avvio: imparo come leggere questo sito")
        session.add(row)
        session.commit()
        session.refresh(row)
    else:
        row = sl.update(session, row.id, confirmed=row.confirmed or body.confirmed, answer=None,
                        **({"status": "avvio"} if row.status == "in_pausa" else {}))
    site_learn_run.start(row.id)
    return _out(row, session)


@router.get("/sources/{source_id}/learn", response_model=LearnOut)
def learning_state(source_id: uuid.UUID, session: SessionDep, user: CurrentUser, after: int = 0) -> LearnOut:
    """Polling: gli eventi nuovi dopo `after` (il `last_n` della risposta precedente)."""
    return _out(_own_row(session, user, source_id), session, after)


class LearnAnswerIn(BaseModel):
    answer: Literal["fatto", "si", "no", "annulla", "riprova"]


@router.post("/sources/{source_id}/learn/answer", response_model=LearnOut)
def answer_learning(source_id: uuid.UUID, body: LearnAnswerIn, session: SessionDep, user: CurrentUser) -> LearnOut:
    row = _own_row(session, user, source_id)
    if row.status in sl.FINAL:
        raise HTTPException(409, "Questo apprendimento è già finito")
    alive = site_learn_run.running(row.id)
    if body.answer == "annulla" or body.answer == "no":
        row = sl.update(session, row.id, event="Annullato dall'utente", answer="annulla",
                        **({} if alive else {"status": "annullata", "question": None}))
        if not alive:
            site_learn_run.drop_unused_session(session, source_id)
        return _out(row, session)
    changes: dict[str, Any] = {"answer": body.answer}
    if body.answer == "si" and row.step != "accesso":  # in accesso il «sì» conferma la pagina, non il costo
        changes["confirmed"] = True
    row = sl.update(session, row.id, event="Risposta ricevuta", question=row.question if alive else None, **changes)
    if not alive:
        site_learn_run.start(row.id)
    return _out(row, session)


class LearnConfirmIn(BaseModel):
    accept: bool


@router.post("/sources/{source_id}/learn/confirm", response_model=LearnOut)
def confirm_learning(source_id: uuid.UUID, body: LearnConfirmIn, session: SessionDep, user: CurrentUser) -> LearnOut:
    """Anteprima accettata (la fonte si attiva) o scartata."""
    row = _own_row(session, user, source_id)
    if row.status != "anteprima":
        raise HTTPException(409, "Non c'è nessuna anteprima da confermare")
    source = _own_source(session, user, source_id)
    if body.accept:
        draft = row.draft or {}
        if draft.get("recipe"):
            site_learn_run.save_recipe(session, source, draft["recipe"])
        clear_off_state(source)
        source.status, source.last_error = "attiva", None
        session.add(source)
        session.commit()
    else:
        site_learn_run.drop_unused_session(session, source_id)
    row = sl.update(session, row.id, status="finita" if body.accept else "annullata", question=None,
                    event="Fonte attivata" if body.accept else "Anteprima scartata")
    return _out(row, session)


@router.post("/sources/{source_id}/learn/redo-login", response_model=LearnOut)
def redo_login(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> LearnOut:
    """«Rifai accesso»: i cookie salvati si cancellano e la finestra si riapre sulla pagina di accesso."""
    source = _own_source(session, user, source_id)
    row = sl.for_source(session, source_id)
    login_url = (row.login_url if row else None) or _recipe_login(session, source)
    if not login_url:
        raise HTTPException(422, "Questo sito non ha una pagina di accesso da rifare")
    if row is not None and site_learn_run.running(row.id):
        raise HTTPException(409, "La finestra di accesso è già aperta")
    site_session.forget(source_id)
    if row is None:
        row = sl.SiteLearning(source_id=source_id, profile_id=source.profile_id)
        session.add(row)
        session.commit()
    row = sl.update(session, row.id, status="avvio", step="accesso", login_url=login_url, only_login=True,
                    question=None,
                    answer=None, event="Rifaccio l'accesso")
    site_learn_run.start(row.id)
    return _out(row, session)


def _recipe_login(session: Session, source: Source) -> str | None:
    from searchjob.jobs.models import SourceRecipe

    saved = session.exec(select(SourceRecipe).where(col(SourceRecipe.source_id) == source.id)).first()
    return ((saved.recipe or {}).get("login") or {}).get("url") if saved else None


@router.delete("/sources/{source_id}/session", response_model=Message)
def forget_credentials(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    """«Dimentica credenziali»: i cookie escono dalla cassaforte; la ricetta resta (la fonte chiederà un nuovo accesso)."""
    _own_source(session, user, source_id)
    site_session.forget(source_id)
    return Message(message="Credenziali dimenticate: per rileggere il sito rifai l'accesso")


@router.get("/profiles/{profile_id}/learning", response_model=list[LearnOut])
def profile_learning(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[LearnOut]:
    """Per «Fonti»: gli apprendimenti del profilo, con quanti aspettano una risposta (`needs_attention`)."""
    profile = session.get(Profile, profile_id)
    if profile is None or profile.owner_id != user.id:
        raise HTTPException(404, "Profilo non trovato")
    rows = session.exec(select(sl.SiteLearning).where(sl.SiteLearning.profile_id == profile_id)).all()
    return [_out(r, session, after=10**9) for r in rows]
