"""Server MCP di SearchJob (spec connettori C §2.3): `python -m searchjob mcp`, trasporto stdio.

Ogni strumento apre una sessione, chiama le funzioni pubbliche (le stesse dell'interfaccia) e restituisce JSON
mascherato; un errore torna come `{"errore": ...}`, mascherato anch'esso."""

import functools
import inspect
import json
import logging
from collections.abc import Callable
from typing import Any, Literal

import anyio
from fastapi import HTTPException
from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations
from pydantic import ValidationError

from searchjob.api.mcp_server import read_tools as r
from searchjob.api.mcp_server import send_tools as snd
from searchjob.api.mcp_server import write_tools as w
from searchjob.api.mcp_server.context import McpError, masked, open_session

log = logging.getLogger(__name__)
Kind = Literal["lettura", "modifica", "invio"]

ANNOTATIONS: dict[Kind, ToolAnnotations] = {
    "lettura": ToolAnnotations(read_only_hint=True, open_world_hint=False),
    "modifica": ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False),
    "invio": ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False,
                             open_world_hint=True),
}

PROFILE = " Con più profili indica `profilo` (id dallo strumento «profili»)."
TOOLS: list[tuple[Callable[..., r.Out], Kind, str]] = [
    (r.profili, "lettura", "Elenca i profili di SearchJob (id e nome)."),
    (r.cerca_annunci, "lettura", "Cerca tra gli annunci trovati da SearchJob, per testo e stato, dal punteggio "
     "più alto." + PROFILE),
    (r.leggi_annuncio, "lettura", "Legge un annuncio: descrizione, requisiti, canale, punteggio, pro e lacune."),
    (r.candidature, "lettura", "Elenca le candidature, filtrabili per stato." + PROFILE),
    (r.leggi_candidatura, "lettura", "Legge una candidatura con il suo registro e la bozza di sollecito."),
    (r.aziende, "lettura", "Elenca le aziende trovate, filtrabili per testo." + PROFILE),
    (r.contatti, "lettura", "Cerca nei contatti di lavoro." + PROFILE),
    (r.appunti, "lettura", "Legge gli appunti privati dell'utente: chiedigli prima il permesso, poi richiama "
     "con confirm: true." + PROFILE),
    (r.stato_importazione, "lettura", "Esito di «aggiungi_annuncio» (id dell'operazione)."),
    (w.aggiungi_annuncio, "modifica", "Aggiunge un annuncio da link o da testo incollato; SearchJob deve essere "
     "acceso per leggerlo." + PROFILE),
    (w.salva_annuncio, "modifica", "Segna un annuncio come salvato."),
    (w.scarta_annuncio, "modifica", "Scarta un annuncio con un motivo: la ricerca impara dallo scarto."),
    (w.prepara_lettera, "modifica", "Prepara una bozza di lettera per un annuncio (verificata, resta in "
     "SearchJob)."),
    (w.prepara_cv, "modifica", "Prepara il CV su misura in PDF per un annuncio (verificato, salvato nei "
     "Documenti di SearchJob)."),
    (w.prepara_sollecito, "modifica", "Prepara la bozza di sollecito di una candidatura inviata (non la invia)."),
    (snd.invia_candidatura, "invio", "Invia la candidatura a un annuncio. Senza confirm: true restituisce solo il "
     "riepilogo da mostrare all'utente; con confirm: true invia, solo dopo il suo sì esplicito."),
    (snd.invia_sollecito, "invio", "Invia la bozza di sollecito salvata. Senza confirm: true restituisce solo il "
     "riepilogo da mostrare all'utente; con confirm: true invia, solo dopo il suo sì esplicito."),
]
KIND = {fn.__name__: kind for fn, kind, _ in TOOLS}


def call(fn: Callable[..., r.Out], **kwargs: Any) -> str:
    """Esegue lo strumento in una sessione sua; ogni uscita, anche d'errore, passa dalla maschera."""
    with open_session() as session:
        profile_id = None
        try:
            profile_id, data = fn(session, **kwargs)
        except McpError as exc:
            data = {"errore": str(exc)}
        except HTTPException as exc:
            data = {"errore": str(exc.detail)}
        except ValidationError as exc:
            data = {"errore": "; ".join(e["msg"].removeprefix("Value error, ") for e in exc.errors())}
        except Exception:
            log.exception("Strumento MCP %s", fn.__name__)
            session.rollback()
            data = {"errore": "Errore imprevisto in SearchJob: riprova o controlla l'app"}
        return json.dumps(masked(session, profile_id, data), ensure_ascii=False, default=str)


def _tool(fn: Callable[..., r.Out]) -> Callable[..., Any]:
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())[1:]  # senza la sessione

    async def run(**kwargs: Any) -> str:  # in un thread: AI e posta non bloccano il server
        return await anyio.to_thread.run_sync(functools.partial(call, fn, **kwargs))

    run.__name__, run.__doc__ = fn.__name__, fn.__doc__
    run.__signature__ = sig.replace(parameters=params, return_annotation=str)  # type: ignore[attr-defined]
    run.__annotations__ = {p.name: p.annotation for p in params} | {"return": str}
    return run


def build() -> MCPServer:
    server = MCPServer("SearchJob", instructions=(
        "Strumenti di SearchJob, il gestionale personale della ricerca di lavoro. I dati personali arrivano "
        "mascherati (segnaposto come <EMAIL_1>): non chiederli in chiaro. Gli strumenti di invio vanno chiamati "
        "prima senza confirm, mostrando il riepilogo all'utente, e con confirm: true solo dopo il suo sì."))
    for fn, kind, description in TOOLS:
        server.tool(name=fn.__name__, description=description, annotations=ANNOTATIONS[kind],
                    structured_output=False)(_tool(fn))
    return server


def unlock_vault() -> None:
    """Apre la cassaforte con la chiave protetta già salvata da SearchJob; mai una cassaforte nuova da qui."""
    from searchjob.core import keyguard
    from searchjob.core.vault import vault

    key = None if vault.is_unlocked else keyguard.load_key()
    if key is not None and not vault.unlock_with_key(key):
        log.warning("Chiave della cassaforte non valida: gli invii resteranno fermi")


def run() -> None:
    unlock_vault()
    build().run("stdio")
