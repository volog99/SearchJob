import os
import shutil
import tempfile
from collections.abc import Generator
from pathlib import Path
from typing import Any

# una cartella temporanea per processo: due pytest nello stesso checkout non si cancellano più il database a
# vicenda (errore 72), e nel repo non resta nessun file
os.environ["SEARCHJOB_TEST_DIR"] = tempfile.mkdtemp(prefix="searchjob-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(os.environ['SEARCHJOB_TEST_DIR'], 'test.db').as_posix()}"
os.environ["START_WORKER"] = "false"
os.environ["ROUTING_ENABLED"] = "false"  # nessuna richiesta OSRM vera nei test (i test del tragitto la riaccendono)
os.environ["SOURCES_ONLINE"] = "false"  # le fonti accese di serie (EURES, Jobicy…) leggono da un client senza rete
os.environ["SERVER_LOG"] = "false"  # nessun file in data/logs durante i test
os.environ["SYSTEM_NOTICES"] = "false"  # nessun avviso vero sul PC (notifications/system.py), anche da notify()
os.environ["SEARCHJOB_COLLAUDO_FETCH"] = "false"  # nessun `git fetch` vero da uno stream del collaudo nei test
# valori finti: i test girano anche senza .env (clone nuovo, worktree)
os.environ.setdefault("SECRET_KEY", "test-secret-key-solo-per-i-test-0123456789")
os.environ.setdefault("FIRST_SUPERUSER", "admin@example.com")
os.environ.setdefault("FIRST_SUPERUSER_PASSWORD", "password-di-prova-123")
os.environ.setdefault("FASTAPI_ENV", "development")  # route private usate dai test

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, col, delete, update

from searchjob.core.config import settings
from searchjob.core.db import engine, init_db
from searchjob.main import app
from searchjob.models import User
from tests import jsonguard, shard
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import get_superuser_token_headers

TEST_DIR = Path(os.environ["SEARCHJOB_TEST_DIR"])
jsonguard.install()


@pytest.fixture(autouse=True)
def no_lost_json_changes() -> Generator[None]:
    """Errore 10: nessun dato aggiunto dentro una colonna JSON senza che venga salvato (`tests/jsonguard.py`)."""
    jsonguard.lost.clear()
    yield
    found, jsonguard.lost[:] = sorted(set(jsonguard.lost)), []
    assert not found, f"modifiche dentro colonne JSON che il commit non salva (errore 10): {found}"


@pytest.fixture(autouse=True)
def no_real_system_notice(monkeypatch: pytest.MonkeyPatch) -> None:
    """T5: nessun processo vero per gli avvisi del sistema (PowerShell, osascript, notify-send), anche se un test
    riaccende `SYSTEM_NOTICES`: chi prova `system.show` sostituisce `_launch` con un esecutore finto."""
    from searchjob.notifications import system

    def _fail(argv: list[str], env: dict[str, str]) -> None:
        pytest.fail(f"avviso di sistema vero nei test: {argv[:1]}")

    monkeypatch.setattr(system, "_launch", _fail)


@pytest.fixture(scope="session", autouse=True)
def test_db_file() -> Generator[None]:
    """Prima fixture di sessione, quindi l'ultima a chiudersi: a fine suite la cartella del processo si
    cancella (su Windows un file ancora aperto resta nella cartella temporanea del sistema, mai nel repo)."""
    yield
    engine.dispose()
    shutil.rmtree(TEST_DIR, ignore_errors=True)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """CI: `PYTEST_PARTE=2/3` esegue solo la seconda di tre parti della suite (tests/shard.py)."""
    keep, skipped = shard.select(items)
    if skipped:
        config.hook.pytest_deselected(items=skipped)
        items[:] = keep


def pytest_sessionfinish(session: pytest.Session) -> None:
    """Con pytest -n anche il processo che coordina i worker importa questo file e crea la sua cartella, ma non
    esegue test né `test_db_file`: la si cancella qui. In serie è già stata cancellata e non succede nulla."""
    shutil.rmtree(TEST_DIR, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def vault_key_dir(tmp_path_factory: pytest.TempPathFactory) -> Generator[None]:
    """La chiave protetta della cassaforte (core/keyguard) nei test va in una cartella temporanea, mai in data/."""
    from searchjob.core import keyguard

    folder = tmp_path_factory.mktemp("chiave-cassaforte")
    original = keyguard.data_dir
    keyguard.data_dir = lambda: folder  # type: ignore[assignment]
    yield
    keyguard.data_dir = original  # type: ignore[assignment]


@pytest.fixture(scope="session", autouse=True)
def raw_data_dir(test_db_file: None) -> Generator[None]:
    """I dati grezzi delle pagine rese (jobs/rawdata) nei test vanno nella cartella del processo, mai in data/."""
    from searchjob.jobs import rawdata

    original, rawdata.RAW_DIR = rawdata.RAW_DIR, TEST_DIR / "grezzi"
    yield
    rawdata.RAW_DIR = original


@pytest.fixture(scope="session", autouse=True)
def db(test_db_file: None) -> Generator[Session]:
    # dipende da test_db_file: si chiude prima che la cartella del database venga cancellata, anche quando
    # un file di test chiede `db` per primo (prima «unable to open database file» a fine file, errore 332)
    SQLModel.metadata.drop_all(engine)  # schema sempre allineato ai modelli
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        init_db(session)
        yield session
        statement = delete(User)
        session.execute(statement)
        session.commit()


@pytest.fixture(scope="module", autouse=True)
def _no_tasks_across_files(db: Session) -> Generator[None]:
    """A fine file i task rimasti in coda si chiudono: il `run_pending()` di un altro file nello stesso processo
    (pytest -n) non li esegue più, né con le sue AI finte né con richieste vere a fonti inventate."""
    yield
    from searchjob.core.tasks import Task

    with Session(engine) as session:
        session.exec(update(Task).where(col(Task.status) == "queued")  # type: ignore[call-overload]
                     .values(status="error", error="Lasciato in coda da un altro file di test"))
        session.commit()


@pytest.fixture(scope="module", autouse=True)
def _no_ai_setup_across_files(db: Session) -> Generator[None]:
    """A fine file si tolgono provider, scelte dei ruoli e chiamate AI: il database è uno per processo e un provider
    in cloud lasciato da un file cambia l'esito di un altro (es. una foto vuota «da confermare», errori-P4bis)."""
    yield
    from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting

    with Session(engine) as session:
        for table in (AiCall, RoleSetting, ProviderConnection):
            session.exec(delete(table))  # type: ignore[call-overload]
        session.commit()


@pytest.fixture(autouse=True)
def classic_mode() -> None:
    """La suite prova la modalità classica (login, utenti, password): «più utenti» acceso prima di ogni test,
    anche se un test precedente ha riportato le impostazioni ai valori di serie. La soglia di voto torna a quella
    di serie: il database è uno per processo e un test che l'alza (10) faceva fallire una ricerca di un altro file
    (test_search, test_batch_score, test_ricerche_r5). Scrive solo se serve."""
    from searchjob.settings.models import AppSettings
    from searchjob.settings.service import get_settings

    with Session(engine) as session:
        app_settings = get_settings(session)
        default_vote = AppSettings().score_threshold
        if not app_settings.multi_user or app_settings.score_threshold != default_vote:
            app_settings.multi_user = True
            app_settings.score_threshold = default_vote
            session.add(app_settings)
            session.commit()


@pytest.fixture(scope="module")
def client() -> Generator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture(scope="module")
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_email(
        client=client, email=settings.EMAIL_TEST_USER, db=db
    )


@pytest.fixture(autouse=True)
def _no_real_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nessun test usa provider reali: rete e token esclusi (i test possono sovrascriverlo)."""
    from searchjob.ai import runner
    from searchjob.ai.providers.base import ProviderError
    from tests.fakes.fake_provider import FakeProvider

    monkeypatch.setattr(runner, "provider_factory",
                        lambda conn: FakeProvider([ProviderError("unavailable", "AI reale disabilitata nei test")] * 50))


@pytest.fixture(autouse=True)
def _no_real_web(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nessun test fa ricerche web reali (ddgs/Tavily): la scoperta fonti riceve zero risultati."""
    from searchjob.jobs import websearch

    class _NoWeb:
        last_error = None

        def search(self, query: str, max_results: int = 10) -> list:  # type: ignore[type-arg]
            return []

    monkeypatch.setattr(websearch, "get_backend", lambda: _NoWeb())


@pytest.fixture(autouse=True)
def _robots_switch_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """«Rispetto di robots.txt» spento come di serie: un test che lo accende non lo lascia acceso agli altri."""
    from searchjob.jobs import manual

    monkeypatch.setattr(manual, "_respect", [False])


@pytest.fixture
def robots_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """L'utente ha acceso «Rispetto di robots.txt»: per i test del blocco su richiesta."""
    from searchjob.jobs import manual

    monkeypatch.setattr(manual, "_respect", [True])


LOOPBACK = {"127.0.0.1", "::1", "localhost"}


@pytest.fixture(autouse=True)
def _no_real_network(monkeypatch: pytest.MonkeyPatch) -> Generator[list[str]]:
    """Guardia: nessun test apre connessioni vere fuori da questo PC (fonti, siti, API). Ogni tentativo trova
    «rete vera disabilitata» e a fine test lo fa fallire con l'indirizzo: serve un trasporto finto
    (`httpx.MockTransport`, respx) o la funzione da sostituire. I server locali dei test restano raggiungibili."""
    import socket

    real, attempts = socket.create_connection, []

    def _guarded(address: tuple[str, int], *args: Any, **kwargs: Any) -> socket.socket:
        host, port = address[0], address[1]
        if str(host) in LOOPBACK:
            return real(address, *args, **kwargs)
        attempts.append(f"{host}:{port}")
        raise ConnectionRefusedError(f"rete vera disabilitata nei test: {host}:{port}")

    monkeypatch.setattr(socket, "create_connection", _guarded)
    yield attempts
    if attempts:
        pytest.fail(f"Il test è uscito in rete senza un trasporto finto: {', '.join(attempts[:5])}")


@pytest.fixture(autouse=True)
def _no_real_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nessuna risoluzione DNS reale nei test: i nomi non si risolvono (i test possono sovrascriverlo)."""
    from searchjob.jobs import webpolicy

    monkeypatch.setattr(webpolicy, "resolve", lambda host: [])


@pytest.fixture(autouse=True)
def _no_real_key_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    """La verifica delle chiavi non esce mai in rete nei test: ogni richiesta trova «servizio non raggiungibile»."""
    import httpx

    from searchjob.ai import keycheck as ai_keycheck
    from searchjob.ai.providers.base import ProviderError
    from searchjob.jobs import keycheck as svc_keycheck

    def _offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rete disabilitata nei test", request=request)

    class _NoProvider:
        def list_models(self) -> list[str]:
            raise ProviderError("unavailable", "AI reale disabilitata nei test")

    monkeypatch.setattr(svc_keycheck, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(_offline)))
    monkeypatch.setattr(ai_keycheck, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(_offline)))
    monkeypatch.setattr(ai_keycheck, "make_provider", lambda conn, key: _NoProvider())
