"""Decisioni del capo sull'invio automatico (spec dell'invio §8): «È partita» / «Invia di nuovo» su un esito incerto
e «Moduli imparati» (conferma dei campi collegati dall'AI, «Dimentica la ricetta»). Le ricette sono dell'utente."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, col, delete, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.applications import ApplicationOut, _out, _owned_app
from searchjob.applications import sent_outcome
from searchjob.applications.forms import recipe as recipes
from searchjob.applications.forms.models import FormLearning, FormRecipe
from searchjob.applications.models import Application
from searchjob.applications.quick_apply import quick_apply
from searchjob.jobs import detect_ats
from searchjob.jobs.models import Job
from searchjob.models import Message
from searchjob.profiles.models import Profile, get_owned_profile

router = APIRouter(tags=["auto-send"])
NOTHING_TO_DECIDE = "L'esito di questa candidatura non è più incerto: ricarica la pagina"
REPLIED = "L'azienda ha già risposto: la candidatura è arrivata, non si invia di nuovo"
NEWER = "Il modulo ha una versione più nuova: ricarica la pagina e controlla i collegamenti"


class OutcomeIn(BaseModel):
    sent: bool  # «È partita» (vero) o «Invia di nuovo» (falso)


@router.post("/applications/{application_id}/outcome", response_model=ApplicationOut)
def decide_outcome(application_id: uuid.UUID, body: OutcomeIn, session: SessionDep,
                   user: CurrentUser) -> ApplicationOut:
    """Su un esito incerto decide il capo. «Invia di nuovo» prepara soltanto: si parte da «Conferma»."""
    app = _owned_app(session, user, application_id)
    if not body.sent and sent_outcome.email_arrived(session, app):
        raise HTTPException(409, REPLIED)
    if not sent_outcome.decide(session, app, sent=body.sent):
        raise HTTPException(409, NOTHING_TO_DECIDE)
    if not body.sent:
        profile = get_owned_profile(session, user, app.profile_id)
        app = quick_apply(session, profile, app.job_id, user_email=user.email, resend=True)
    return _out(session, app)


class PendingFieldOut(BaseModel):
    name: str
    canonical: str


class FormRecipeOut(BaseModel):
    id: uuid.UUID
    ats: str
    tenant: str
    company: str | None = None  # dalle candidature a quel modulo
    version: int
    status: str  # nuova | fidata | da_reimparare
    last_ok_at: datetime | None
    pending: list[PendingFieldOut]  # campi collegati dall'AI da confermare


def _recipe_out(row: FormRecipe) -> FormRecipeOut:
    return FormRecipeOut(id=row.id, ats=row.ats, tenant=row.tenant, version=row.version, status=row.status,
                         last_ok_at=row.last_ok_at,
                         pending=[PendingFieldOut(name=n, canonical=c) for n, c in recipes.pending_mapping(row)])


def _owned_recipe(session: Session, owner_id: uuid.UUID, recipe_id: uuid.UUID) -> FormRecipe:
    row = session.get(FormRecipe, recipe_id)
    if row is None or row.owner_id != owner_id:
        raise HTTPException(404, "Ricetta del modulo non trovata")
    return row


@router.get("/form-recipes", response_model=list[FormRecipeOut])
def list_form_recipes(session: SessionDep, user: CurrentUser) -> list[FormRecipeOut]:
    """«Moduli imparati»: l'ultima versione di ogni modulo."""
    rows = session.exec(select(FormRecipe).where(FormRecipe.owner_id == user.id)
                        .order_by(col(FormRecipe.ats), col(FormRecipe.tenant), col(FormRecipe.version))).all()
    latest = {(r.ats, r.tenant): r for r in rows}
    names = _company_names(session, user.id)
    out = []
    for row in latest.values():
        try:  # una ricetta illeggibile non toglie le altre dall'elenco (e si può dimenticare)
            out.append(_recipe_out(row))
        except ValueError:
            out.append(FormRecipeOut(id=row.id, ats=row.ats, tenant=row.tenant, version=row.version,
                                     status="da_reimparare", last_ok_at=row.last_ok_at, pending=[]))
    for item in out:
        item.company = names.get((item.ats, item.tenant)) if item.tenant else None
    return out


def _company_names(session: Session, owner_id: uuid.UUID) -> dict[tuple[str, str], str]:
    found = session.exec(select(Job).join(Application, col(Application.job_id) == col(Job.id))
                         .join(Profile, col(Profile.id) == col(Application.profile_id))
                         .where(Profile.owner_id == owner_id)).all()
    names: dict[tuple[str, str], str] = {}
    for job in found:
        data = job.data or {}
        url = data.get("apply_url") or job.url or ""
        key = recipes.recipe_key(url, detect_ats(url))
        if key and data.get("company"):
            names[key] = data["company"]
    return names


@router.post("/form-recipes/{recipe_id}/confirm", response_model=FormRecipeOut)
def confirm_form_mapping(recipe_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> FormRecipeOut:
    row = _owned_recipe(session, user.id, recipe_id)
    newest = recipes.current(session, user.id, row.ats, row.tenant, base=not row.tenant)
    if newest is None or newest.id != row.id:  # si conferma solo ciò che si è letto
        raise HTTPException(409, NEWER)
    return _recipe_out(recipes.confirm_mapping(session, user.id, row.id))


@router.delete("/form-recipes/{recipe_id}", response_model=Message)
def forget_form_recipe(recipe_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    """«Dimentica la ricetta»: tutte le versioni e l'apprendimento in sospeso di quel modulo."""
    row = _owned_recipe(session, user.id, recipe_id)
    ats, tenant = row.ats, row.tenant
    for model in (FormRecipe, FormLearning):
        session.exec(delete(model).where(col(model.owner_id) == user.id, col(model.ats) == ats,
                                         col(model.tenant) == tenant))
    session.commit()
    return Message(message="Ricetta dimenticata: il modulo si impara di nuovo al prossimo invio")
