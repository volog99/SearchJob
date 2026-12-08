import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from searchjob.api.main import api_router
from searchjob.core.actor import ResetActor
from searchjob.core.config import settings
from searchjob.core.logs import setup_server_log
from searchjob.core.tasks import start_worker
from searchjob.monitor import MonitorErrors

FRONTEND_DIR = Path(__file__).parent / "frontend"
logger = logging.getLogger("searchjob")


def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}"




def _add_default_sources() -> None:
    """Fonti predefinite mancanti per ogni profilo, prima del worker (la ricerca pianificata le trova già)."""
    from sqlmodel import Session

    from searchjob.core.db import engine
    from searchjob.jobs.sources import ensure_defaults_for_all

    try:
        with Session(engine) as session:
            ensure_defaults_for_all(session)
    except Exception:  # noqa: BLE001 - mai un avvio bloccato: le fonti mancanti si aggiungono al prossimo avvio
        logger.exception("Fonti predefinite non aggiunte all'avvio")


def _apply_limits() -> None:
    """Ritmo e robots.txt scelti in Limiti valgono dall'avvio, non solo dal primo giro di ricerca."""
    from sqlmodel import Session

    from searchjob.core.db import engine
    from searchjob.jobs.limits import apply_saved

    try:
        with Session(engine) as session:
            apply_saved(session)
    except Exception:  # noqa: BLE001 - mai un avvio bloccato: restano i valori di serie
        logger.exception("Limiti delle fonti non applicati all'avvio")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    from searchjob.core.backup import apply_pending_restore
    from searchjob.core.files import FILES_DIR

    if settings.SERVER_LOG:
        setup_server_log()
    logger.info("SearchJob acceso")
    apply_pending_restore(FILES_DIR.parent)
    from searchjob.core.db import optimize_db

    optimize_db()
    _add_default_sources()
    _apply_limits()
    from searchjob.core import keyguard
    from searchjob.core.vault import vault

    try:
        keyguard.auto_unlock(vault)  # cassaforte aperta da sola con la chiave protetta (spec 2026-11-12)
    except Exception:  # noqa: BLE001 - mai un avvio bloccato: si apre con la master password
        logger.warning("Cassaforte non aperta all'avvio: serve la master password")
    from searchjob.collaudo import git, write_key

    write_key()  # solo il server della colonna «carlo»; non solleva mai
    git.start()  # SHA di HEAD una volta e PR unite senza fetch; senza git tutto None, non solleva mai
    if settings.START_WORKER:
        start_worker()
    from searchjob.assistant.devmode.rollback import clear_pending

    clear_pending(FILES_DIR.parent)  # l'app è partita: una personalizzazione appena applicata funziona
    yield
    from searchjob.core.db import engine

    engine.dispose()  # connessioni chiuse: il -wal si riversa nel database prima di un ripristino
    logger.info("SearchJob spento")


app = FastAPI(
    lifespan=lifespan,
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)

app.add_middleware(MonitorErrors)  # errori non gestiti nel monitor: modello della rotta e classe, poi rilancia
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_HOST],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ResetActor)  # l'ultimo aggiunto è il più esterno: si azzera prima di tutto il resto

app.include_router(api_router, prefix=settings.API_V1_STR)
if FRONTEND_DIR.is_dir():  # build del frontend copiata qui dal Dockerfile
    app.frontend("/", directory=FRONTEND_DIR)
