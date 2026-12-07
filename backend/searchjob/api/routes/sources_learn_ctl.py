"""«Impara un sito» (F56), comandi dell'utente: Pausa, Avanti un passo, Rivedi e Correggi a mano.

Solo il proprietario del profilo. «Correggi a mano» cambia solo i selettori e, con una conferma, la pagina di
accesso: l'indirizzo di partenza non si tocca e non c'è nessuna chiamata all'AI."""

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.sources_learn import LearnOut, _out, _own_row, _own_source
from searchjob.jobs import site_learn_run, site_session
from searchjob.jobs import site_learning as sl
from searchjob.jobs.domains import same_site
from searchjob.jobs.recipe import FieldSel, Login, Recipe

router = APIRouter(tags=["sources"])


@router.post("/sources/{source_id}/learn/pause", response_model=LearnOut)
def pause_learning(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> LearnOut:
    """«Pausa»: il lavoro si ferma al prossimo punto sicuro (la finestra si chiude, il lavoro fatto resta)."""
    row = _own_row(session, user, source_id)
    if row.status in sl.FINAL or row.status in ("in_pausa", "anteprima"):
        raise HTTPException(409, "Non c'è un lavoro da mettere in pausa")
    if site_learn_run.running(row.id):
        row = sl.update(session, row.id, event="Pausa richiesta", answer="pausa")
    else:
        row = sl.update(session, row.id, event="In pausa", status="in_pausa", question=None, answer=None)
    return _out(row, session)


@router.post("/sources/{source_id}/learn/step", response_model=LearnOut)
def step_learning(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> LearnOut:
    """«Avanti un passo»: da una pausa, un solo passo (accesso o lettura) e di nuovo in pausa."""
    row = _own_row(session, user, source_id)
    if row.status != "in_pausa":
        raise HTTPException(409, "«Avanti un passo» vale solo da una pausa")
    if site_learn_run.running(row.id):
        raise HTTPException(409, "Il lavoro sta ancora finendo il passo: riprova tra un momento")
    if row.question:
        raise HTTPException(409, "C'è una domanda a cui rispondere")
    row = sl.update(session, row.id, event="Avanti di un passo", status="avvio", answer=None)
    site_learn_run.start(row.id, one_step=True)
    return _out(row, session)


class LearnReviewIn(BaseModel):
    confirmed: bool = False  # l'utente ha appena visto il costo della nuova lettura e lo accetta


@router.post("/sources/{source_id}/learn/review", response_model=LearnOut)
def review_learning(source_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                    body: LearnReviewIn | None = None) -> LearnOut:
    """«Rivedi»: rilegge il sito da capo con l'accesso già salvato (niente nuovo accesso)."""
    row = _own_row(session, user, source_id)
    if site_learn_run.running(row.id) or row.status not in (*sl.FINAL, "anteprima"):
        raise HTTPException(409, "Il lavoro è in corso: aspetta la fine o mettilo in pausa")
    if row.login_url and not site_session.has(source_id):
        raise HTTPException(409, "Serve rifare l'accesso: la sessione non è più salvata")
    # la rilettura usa l'AI: il «sì» del primo giro non vale; senza un nuovo «sì» il lavoro chiede il costo
    row = sl.update(session, row.id, event="Rileggo il sito da capo", status="avvio", step="lettura", question=None,
                    answer=None, draft=None, only_login=False,
                    confirmed=bool(body and body.confirmed))
    site_learn_run.start(row.id)
    return _out(row, session)


class SelectorsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: FieldSel | None = None
    url: FieldSel | None = None
    company: FieldSel | None = None
    location: FieldSel | None = None
    date: FieldSel | None = None
    salary: FieldSel | None = None


class LearnCorrectIn(BaseModel):
    """Solo ciò che si può correggere: nessun campo per l'indirizzo di partenza."""
    model_config = ConfigDict(extra="forbid")
    list_item: str | None = Field(default=None, min_length=1, max_length=300)
    fields: SelectorsIn | None = None
    pagination_next: str | None = Field(default=None, min_length=1, max_length=300)
    logged_in: str | None = Field(default=None, min_length=1, max_length=300)
    login_url: str | None = Field(default=None, max_length=1000)
    confirm_login: bool = False  # l'utente ha visto l'indirizzo completo di un altro sito e lo accetta
    confirm_login_url: str | None = Field(default=None, max_length=1000)  # proprio quell'indirizzo, non un altro

    @field_validator("login_url")
    @classmethod
    def _http(cls, value: str | None) -> str | None:
        if value and not value.lower().startswith(("http://", "https://")):
            raise ValueError("La pagina di accesso deve essere un indirizzo http(s)")
        return value or None


def _corrected(recipe: dict[str, Any], body: LearnCorrectIn) -> Recipe:
    data = Recipe.model_validate(recipe).model_dump(exclude_none=True)
    if body.list_item:
        data["list_item"] = body.list_item
    for name, sel in (body.fields.model_dump(exclude_none=True) if body.fields else {}).items():
        data["fields"][name] = sel
    if body.pagination_next:
        data["pagination"] = {**data.get("pagination", {}), "next": body.pagination_next}
    if body.logged_in and data.get("login"):
        data["login"] = {**data["login"], "logged_in": body.logged_in}
    try:
        return Recipe.model_validate(data)  # selettori non validi: rifiutati qui, non a metà lettura
    except ValidationError as exc:
        raise HTTPException(422, "; ".join(str(e["msg"]).removeprefix("Value error, ") for e in exc.errors())) from exc


@router.post("/sources/{source_id}/learn/correct", response_model=LearnOut)
def correct_learning(source_id: uuid.UUID, body: LearnCorrectIn, session: SessionDep, user: CurrentUser) -> LearnOut:
    """«Correggi a mano»: sull'anteprima si correggono i selettori (e, con conferma, la pagina di accesso); l'anteprima
    si rifà sulle stesse pagine, senza AI."""
    row = _own_row(session, user, source_id)
    source = _own_source(session, user, source_id)
    recipe_data = (row.draft or {}).get("recipe")
    if row.status != "anteprima" or not recipe_data:
        raise HTTPException(409, "Si corregge a mano solo quando c'è un'anteprima")
    if not body.model_dump(exclude_none=True, exclude={"confirm_login", "confirm_login_url"}):
        raise HTTPException(422, "Niente da correggere")
    recipe = _corrected(recipe_data, body)
    changes: dict[str, Any] = {}
    if body.login_url and body.login_url != row.login_url:
        if not same_site(body.login_url, source.config.get("url") or ""):
            if not body.login_url.lower().startswith("https://"):
                raise HTTPException(422, "La pagina di accesso di un altro sito deve essere https")
            if not (body.confirm_login and body.confirm_login_url == body.login_url):  # solo l'indirizzo visto
                raise HTTPException(409, "La pagina di accesso non è sul sito della fonte. Apro questo indirizzo? "
                                         f"{body.login_url}")
        login = recipe.login.model_copy(update={"url": body.login_url}) if recipe.login else Login(
            url=body.login_url)
        recipe = recipe.model_copy(update={"login": login})
        changes |= {"login_url": body.login_url, "login_ok": True}
    preview = (row.draft or {}).get("preview", [])
    note = "Anteprima rifatta con le istruzioni corrette"
    try:
        preview = site_learn_run.rerun_preview(session, row, recipe)
    except Exception:  # noqa: BLE001 - la pagina non si legge ora: resta l'anteprima di prima, e lo si dice
        note = "Istruzioni corrette, ma la pagina non si è letta: l'anteprima è quella di prima"
    draft = {**(row.draft or {}), "recipe": recipe.model_dump(exclude_none=True), "preview": preview}
    row = sl.update(session, row.id, event=note, draft=draft, **changes)
    return _out(row, session)
