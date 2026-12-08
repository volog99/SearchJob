"""Collaudo (solo amministratore): voci del giro, esiti per colonna, screenshot, righe del Monitor e flusso SSE.

Lo script della sessione `collaudo` entra con la chiave locale (`X-Collaudo-Chiave`, solo da 127.0.0.1, solo sul
server «carlo») e solo sulle rotte che usano `_admin_or_key`; con la chiave `GET /stato` non dà note né titoli. Ogni
server scrive una colonna sola (`COLLAUDO_COLONNA`). Il flusso legge `esiti.jsonl` del giro corrente su disco (lo
scrive anche l'altro server): id `<giro>:<byte>`, «azzera» se il giro è cambiato o la posizione non vale più.

Missioni (spec missioni-collaudo): `GET /missioni` (stati già calcolati, con la chiave senza titoli né note),
`POST /verdetti` (colonna del server), `POST /pr` (collega o scollega una PR a un difetto), `GET /git` (PR unite e
novità) e l'evento `cambiato` del flusso. Le scritture sul giro passato danno 409.
"""

import contextlib
from collections.abc import AsyncIterable, Callable, Coroutine, Iterator
from datetime import datetime
from typing import Annotated, Any, Literal

import anyio
from fastapi import APIRouter, Depends, Form, Header, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, Response
from fastapi.routing import APIRoute
from fastapi.security import OAuth2PasswordBearer
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field
from sqlmodel import Session

from searchjob import collaudo
from searchjob.api.deps import TokenDep, get_current_active_superuser, get_current_user
from searchjob.collaudo import (
    Attempt,
    AttemptIn,
    Column,
    Git,
    Group,
    Item,
    ItemState,
    MissionId,
    MissionState,
    PrLink,
    PrLinkIn,
    Round,
    Verdict,
    VerdictIn,
)
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.monitor import MonitorEntry


class _NoInputRoute(APIRoute):
    """Un 422 di validazione cita campo e regola, mai il valore inviato (nota, titolo): la spec vuole solo id."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def without_input(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                errors = [{k: v for k, v in e.items() if k != "input"} for e in exc.errors()]
                raise RequestValidationError(errors) from None

        return without_input


router = APIRouter(prefix="/collaudo", tags=["collaudo"], route_class=_NoInputRoute)

POLL_SECONDS = 0.5
STREAM_SECONDS = 25.0
RECHECK_SECONDS = 5.0
MAX_SHOT_BYTES = 10 * 1024 * 1024

_optional_token = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/login/access-token", auto_error=False)


class CollaudoItemsOut(BaseModel):
    giro: Round | None
    voci: list[Item]
    gruppi: list[Group]


class CollaudoStateOut(BaseModel):
    giro: Round | None
    stati: list[ItemState]


class CollaudoRoundIn(BaseModel):
    nota: str | None = Field(default=None, max_length=2000)


class CollaudoBeginIn(BaseModel):
    voce: str
    colonna: Column
    se_manca: bool = False  # riaperture della missione: un inizio già segnato (meno di 30 minuti) resta


class CollaudoBeginOut(BaseModel):
    inizio: datetime


class CollaudoRecordIn(AttemptIn):
    colonna: Column
    missione: MissionId | None = None
    giro: int | None = None  # il giro che la finestra mostra: se non è più il corrente, 409


class CollaudoVerdictPost(VerdictIn):
    colonna: Column


class CollaudoMissionsOut(BaseModel):
    giro: Round | None
    colonna: Column
    missioni: list[MissionState]


class CollaudoShotOut(BaseModel):
    nome: str


class CollaudoMonitorOut(BaseModel):
    parziale: bool
    righe: list[MonitorEntry]


class CollaudoConfigOut(BaseModel):
    colonna: Column
    registro_disponibile: bool
    registro: str
    messaggio: str | None


@contextlib.contextmanager
def _errors() -> Iterator[None]:
    """Eccezioni del modulo → codici HTTP con il loro messaggio (già in italiano, senza nomi di classi)."""
    try:
        yield
    except (collaudo.RegistryUnavailable, collaudo.RegistryBusy, collaudo.ItemsUnavailable) as exc:
        raise HTTPException(503, str(exc)) from None
    except (collaudo.NoRound, collaudo.PastRound) as exc:
        raise HTTPException(409, str(exc)) from None
    except (collaudo.UnknownItem, collaudo.UnknownShot, collaudo.UnknownStep, collaudo.NotADefect,
            collaudo.VerdictRefused) as exc:
        raise HTTPException(422, str(exc)) from None
    except collaudo.ShotTooLarge as exc:
        raise HTTPException(413, str(exc)) from None
    except collaudo.ShotNotImage as exc:
        raise HTTPException(415, str(exc)) from None


def _admin(token: str) -> None:
    """Solo l'amministratore, con una sessione propria chiusa subito (anche per il flusso)."""
    with Session(engine) as session:
        get_current_active_superuser(get_current_user(session, token))


def _admin_or_key(request: Request, token: Annotated[str | None, Depends(_optional_token)]) -> bool:
    """Amministratore oppure chiave locale (vero se entra con la chiave). Con l'intestazione della chiave conta solo
    la chiave: sbagliata, da un altro host o sul server del capo è 401."""
    header = request.headers.get(collaudo.KEY_HEADER)
    if header is not None:
        if collaudo.key_ok(header, request.client.host if request.client else None):
            return True
        raise HTTPException(401, "Chiave del collaudo non valida")
    if token is None:
        raise HTTPException(401, "Sessione non valida: accedi di nuovo", headers={"WWW-Authenticate": "Bearer"})
    _admin(token)
    return False


ByKey = Annotated[bool, Depends(_admin_or_key)]
AdminOnly = [Depends(get_current_active_superuser)]


def _own_column(column: Column) -> None:
    if column != settings.COLLAUDO_COLONNA:
        raise HTTPException(403, f"Questo server scrive solo la colonna «{settings.COLLAUDO_COLONNA}»")


def _round(number: int | None) -> Round | None:
    """Il giro chiesto (404 se non c'è) o quello corrente (None se non ce n'è nessuno)."""
    return collaudo.current_round() if number is None else _numbered_round(number)


def _numbered_round(number: int) -> Round:
    found = collaudo.find_round(number)
    if found is None:
        raise HTTPException(404, f"Giro {number} non trovato")
    return found


def _for(r: Round, by_key: bool) -> Round:
    """Il giro per chi lo chiede: con la chiave (lo script, poi una sessione AI) senza la nota del giro."""
    return r.model_copy(update={"nota": None}) if by_key else r


@router.get("/voci", response_model=CollaudoItemsOut)
def collaudo_items(by_key: ByKey, giro: int | None = None) -> CollaudoItemsOut:
    with _errors():
        r = _round(giro)
        if r is None:
            return CollaudoItemsOut(giro=None, voci=[], gruppi=[])
        _sync(r)
        return CollaudoItemsOut(giro=_for(r, by_key), voci=collaudo.items(r), gruppi=collaudo.groups())


@router.get("/giri", response_model=list[Round], dependencies=AdminOnly)
def collaudo_rounds() -> list[Round]:
    with _errors():
        return collaudo.rounds()


@router.post("/giri", response_model=Round)
def collaudo_open_round(body: CollaudoRoundIn, by_key: ByKey) -> Round:
    with _errors():
        return _for(collaudo.open_round(body.nota), by_key)


def _sync(r: Round) -> None:
    """Sul giro corrente le voci e le missioni nuove del repo vanno in `aggiunte.jsonl` (i giri passati sono fermi)."""
    current = collaudo.current_round()
    if current is not None and current.numero == r.numero:
        collaudo.sync_additions(r)


def _without_text(a: Attempt | None) -> Attempt | None:
    if a is None:
        return None
    defect = a.difetto.model_copy(update={"titolo": None}) if a.difetto else None
    return a.model_copy(update={"nota": None, "difetto": defect})


@router.get("/stato", response_model=CollaudoStateOut)
def collaudo_state(by_key: ByKey, giro: int | None = None) -> CollaudoStateOut:
    """Ultima prova per voce e colonna. Con la chiave (lo script, poi una sessione AI) senza note né titoli."""
    with _errors():
        r = _round(giro)
        if r is None:
            return CollaudoStateOut(giro=None, stati=[])
        links = collaudo.pr_links(r)
        states = [s.model_copy(update={"carlo": s.carlo and collaudo.with_pr(s.carlo, links),
                                       "capo": s.capo and collaudo.with_pr(s.capo, links)})
                  for s in collaudo.state(r)]
    if by_key:
        r = _for(r, by_key)
        states = [s.model_copy(update={"carlo": _without_text(s.carlo), "capo": _without_text(s.capo)}) for s in states]
    return CollaudoStateOut(giro=r, stati=states)


@router.get("/voci/{voce}/storia", response_model=list[Attempt], dependencies=AdminOnly)
def collaudo_history(voce: str, giro: int | None = None) -> list[Attempt]:
    with _errors():
        r = _round(giro)
        return collaudo.history(r, voce) if r is not None else []


@router.post("/inizio", response_model=CollaudoBeginOut)
def collaudo_begin(body: CollaudoBeginIn, _by_key: ByKey) -> CollaudoBeginOut:
    _own_column(body.colonna)
    with _errors():
        return CollaudoBeginOut(inizio=collaudo.begin(body.colonna, body.voce, if_missing=body.se_manca))


@router.post("/esiti", response_model=Attempt)
def collaudo_record(body: CollaudoRecordIn, _by_key: ByKey) -> Attempt:
    _own_column(body.colonna)
    with _errors():
        data = AttemptIn(**body.model_dump(exclude={"colonna", "missione", "giro"}))
        return collaudo.record(body.colonna, data, missione=body.missione, giro=body.giro)


def _mission_without_text(m: MissionState) -> MissionState:
    """Con la chiave: niente titolo del difetto e niente nota del verdetto (la nota della prova qui non c'è mai)."""
    steps = [s.model_copy(update={"titolo": None}) for s in m.passi]
    testers = [t.model_copy(update={"verdetto": t.verdetto and t.verdetto.model_copy(update={"nota": None})})
               for t in m.colonne]
    return m.model_copy(update={"passi": steps, "colonne": testers})


@router.get("/missioni", response_model=CollaudoMissionsOut)
def collaudo_missions(by_key: ByKey, giro: int | None = None) -> CollaudoMissionsOut:
    """Missioni del giro con stato, gruppo (per la colonna di questo server), passi, verdetti e PR collegate."""
    with _errors():
        r = _round(giro)
        if r is None:
            return CollaudoMissionsOut(giro=None, colonna=settings.COLLAUDO_COLONNA, missioni=[])
        _sync(r)
        states = collaudo.mission_states(r)
    if by_key:
        r, states = _for(r, by_key), [_mission_without_text(m) for m in states]
    return CollaudoMissionsOut(giro=r, colonna=settings.COLLAUDO_COLONNA, missioni=states)


@router.post("/verdetti", response_model=Verdict)
def collaudo_verdict(body: CollaudoVerdictPost, by_key: ByKey) -> Verdict:
    """Verdetto della colonna del server; con la chiave la risposta è senza nota, come in `/missioni`."""
    _own_column(body.colonna)
    with _errors():
        row = collaudo.record_verdict(body.colonna, VerdictIn(**body.model_dump(exclude={"colonna"})))
    return row.model_copy(update={"nota": None}) if by_key else row


@router.post("/pr", response_model=PrLink)
def collaudo_pr(body: PrLinkIn, _by_key: ByKey) -> PrLink:
    """Collega (o scollega con `pr: null`) una PR al difetto di una prova del giro corrente, di qualunque colonna."""
    with _errors():
        return collaudo.link_pr(body)


@router.get("/git", response_model=Git)
def collaudo_git(_by_key: ByKey) -> Git:
    """PR unite (`qui` nel codice che gira, `github` solo su GitHub) e commit nuovi di `origin/main`; senza git null."""
    collaudo.git.refresh()
    return collaudo.git.snapshot()


@router.post("/screenshot", response_model=CollaudoShotOut)
def collaudo_screenshot(file: UploadFile, voce: Annotated[str, Form()], colonna: Annotated[Column, Form()],
                        _by_key: ByKey) -> CollaudoShotOut:
    """PNG, JPEG o WebP fino a 10 MB, ricodificato in WebP. `def` (SE-4): il modulo è già ricevuto."""
    _own_column(colonna)
    data = file.file.read(MAX_SHOT_BYTES + 1)
    with _errors():
        if len(data) > MAX_SHOT_BYTES:
            raise collaudo.ShotTooLarge()
        r = collaudo.current_round()
        if r is None:
            raise collaudo.NoRound()
        return CollaudoShotOut(nome=collaudo.save_shot(r, voce, data))


@router.get("/screenshot/{giro}/{voce}/{nome}", response_class=FileResponse, dependencies=AdminOnly)
def collaudo_screenshot_file(giro: int, voce: str, nome: str) -> FileResponse:
    with _errors():
        r = _numbered_round(giro)
        try:
            path = collaudo.shot_file(r, voce, nome)
        except (FileNotFoundError, ValueError):
            raise HTTPException(404, "Screenshot non trovato") from None
    return FileResponse(path, media_type="image/webp", headers={"X-Content-Type-Options": "nosniff"})


@router.get("/monitor/{giro}/{voce}/{prova}", response_model=CollaudoMonitorOut, dependencies=AdminOnly)
def collaudo_monitor_rows(giro: int, voce: str, prova: int) -> CollaudoMonitorOut:
    with _errors():
        r = _numbered_round(giro)
        try:
            partial, rows = collaudo.monitor_rows(r, voce, prova)
        except ValueError:
            raise HTTPException(404, "Prova non trovata") from None
    return CollaudoMonitorOut(parziale=partial, righe=rows)


@router.get("/config", response_model=CollaudoConfigOut, dependencies=AdminOnly)
def collaudo_config() -> CollaudoConfigOut:
    """Colonna di questo server e stato del registro (la finestra mostra il percorso se non è disponibile)."""
    try:
        path, message = collaudo.registry(), None
    except collaudo.RegistryUnavailable as exc:
        path, message = exc.path, str(exc)
    return CollaudoConfigOut(colonna=settings.COLLAUDO_COLONNA, registro_disponibile=message is None,
                             registro=str(path), messaggio=message)


# --- flusso -----------------------------------------------------------------------------------------------------

Read = tuple[Literal["fermo", "vuoto", "righe"], bool, int, int, list[tuple[int, Attempt]]]


def _parse_id(last: str | None) -> tuple[int, int] | None:
    """(giro, byte) da `Last-Event-ID`; None se manca o non è nel formato."""
    if last is None:
        return None
    giro, _, pos = last.partition(":")
    ok = all(p.isascii() and p.isdigit() and len(p) <= 12 for p in (giro, pos))
    return (int(giro), int(pos)) if ok else None


def _read(where: tuple[int, int] | None, first: bool) -> Read:
    """(stato, azzera, giro, posizione, righe) letti dal disco nel pool di thread."""
    try:
        r = collaudo.current_round()
    except collaudo.RegistryUnavailable:
        return "fermo", False, 0, 0, []
    if r is None:
        return "vuoto", False, 0, 0, []
    reset = not first and (where is None or where[0] != r.numero)
    offset = 0 if reset or where is None else where[1]
    try:
        end, rows = collaudo.tail(r, offset)
    except collaudo.StaleOffset:
        reset = True
        end, rows = collaudo.tail(r, 0)
    except OSError:
        return "fermo", False, 0, 0, []
    return "righe", reset, r.numero, end, rows


SYNCED = ("voci", "missioni")


def _changes(seen: dict[str, str], retry_sync: bool) -> tuple[dict[str, str], list[str], bool]:
    """(versioni, `cosa` cambiate, sync da ripetere), nel pool di thread. Avvia il fetch se serve; quando cambiano
    voci o missioni del repo le scrive in `aggiunte.jsonl` (se l'altro server ha il blocco, si riprova al giro dopo).
    Solo id, dimensioni e hash: nessun testo."""
    collaudo.git.maybe_fetch()
    try:
        r = collaudo.current_round()
        if r is None:
            now = {"git": collaudo.git.state_hash()}
        else:
            now = collaudo.revisions(r)
            if retry_sync or any(now[k] != seen.get(k) for k in SYNCED):
                try:
                    collaudo.sync_additions(r)
                    retry_sync = False
                except (collaudo.RegistryBusy, OSError):
                    retry_sync = True
                now = collaudo.revisions(r)
    except (collaudo.RegistryUnavailable, OSError):
        return seen, [], retry_sync
    return now, [k for k, v in now.items() if seen.get(k) != v], retry_sync


def _still_admin(token: str) -> bool:
    try:
        _admin(token)
        return True
    except Exception:  # noqa: BLE001 - 401/403 o database che non risponde: il flusso si chiude, il client riprova
        return False


def _stream_admin(token: TokenDep) -> None:
    _admin(token)


@router.get("/stream", response_class=EventSourceResponse, dependencies=[Depends(_stream_admin)])
async def collaudo_stream(token: TokenDep,
                          last_event_id: Annotated[str | None, Header()] = None) -> AsyncIterable[Attempt]:
    # Ogni prova esce in un `ServerSentEvent` «esito» con id `<giro>:<byte dopo la riga>`; «azzera» quando la vista
    # del client va rifatta (giro nuovo, posizione oltre la fine o a metà riga, id illeggibile). «cambiato» (senza id,
    # solo `cosa` e `versione`) esce a ogni collegamento e a ogni cambio di voci, missioni, verdetti, PR o stato git.
    deadline = anyio.current_time() + STREAM_SECONDS
    recheck_at = anyio.current_time() + RECHECK_SECONDS
    where, first = _parse_id(last_event_id), last_event_id is None
    seen: dict[str, str] = {}
    retry_sync = False
    await anyio.to_thread.run_sync(collaudo.git.stream_opened)
    try:
        while True:
            if anyio.current_time() >= recheck_at:
                if not await anyio.to_thread.run_sync(_still_admin, token):
                    return
                recheck_at = anyio.current_time() + RECHECK_SECONDS
            status, reset, number, end, rows = await anyio.to_thread.run_sync(_read, where, first)
            if status == "fermo":
                return  # registro non disponibile: il client si ricollega e la finestra lo dice da `/config`
            if status == "righe":
                if reset:
                    # con l'id il client riparte da capo del giro nuovo: un giro vuoto non azzera a ogni ricollegamento
                    yield ServerSentEvent(event="azzera", id=f"{number}:0", data={})  # type: ignore[misc]
                for pos, attempt in rows:
                    yield ServerSentEvent(event="esito", id=f"{number}:{pos}", data=attempt)  # type: ignore[misc]
                where, first = (number, end), False
            seen, changed, retry_sync = await anyio.to_thread.run_sync(_changes, seen, retry_sync)
            for what in changed:
                yield ServerSentEvent(event="cambiato", data={"cosa": what, "versione": seen[what]})  # type: ignore[misc]
            if anyio.current_time() >= deadline:
                return
            await anyio.sleep(POLL_SECONDS)
    finally:
        with anyio.CancelScope(shield=True):  # anche a client scollegato (cancellazione) il contatore scende
            await anyio.to_thread.run_sync(collaudo.git.stream_closed)
