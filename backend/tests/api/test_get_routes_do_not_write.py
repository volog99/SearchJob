"""Regole 68 e 110, versione dinamica: si chiamano tutte le GET dell'app su un database appena nato (senza la riga
delle impostazioni) e si contano le scritture SQL, comprese quelle fatte dai servizi che la rotta chiama (il
controllo AST di `test_error_rules_code.py` guarda solo il codice della rotta)."""

import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, delete

from searchjob.ai.models import RoleConfig
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.main import app
from searchjob.settings.models import AppSettings

WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)


@contextmanager
def _sql_writes() -> Iterator[list[str]]:
    found: list[str] = []

    def record(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        if WRITE.match(statement):
            found.append(" ".join(statement.split()[:3]))

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield found
    finally:
        event.remove(engine, "before_cursor_execute", record)


def _forget_settings() -> None:
    with Session(engine) as session:
        session.exec(delete(AppSettings))  # type: ignore[call-overload]
        session.commit()


def test_no_get_route_writes_to_the_database(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    created = client.post(f"{settings.API_V1_STR}/profiles", headers=superuser_token_headers, json={"name": f"Prova {uuid.uuid4()}"})  # database condiviso
    assert created.status_code in (200, 201), created.text
    profile_id = created.json()["id"]
    paths = [path for path, ops in app.openapi()["paths"].items() if "get" in ops]
    assert len(paths) >= 50, "il controllo non trova più le rotte GET"
    written: dict[str, list[str]] = {}
    statuses: dict[str, int] = {}
    for path in paths:
        url = path.replace("{profile_id}", profile_id)
        url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), url)
        _forget_settings()
        with _sql_writes() as found:
            statuses[path] = client.get(url, headers=superuser_token_headers, params={"profile_id": profile_id}).status_code
        if found:
            written[path] = sorted(set(found))
    # le tre che scrivevano arrivano davvero in fondo (non si fermano a un 404)
    for path in ("/settings/app", "/users/signup-open", "/profiles/{profile_id}/insights"):
        full = settings.API_V1_STR + path
        assert statuses[full] == 200, (path, statuses[full])
    assert written == {}, f"rotte GET che scrivono (regole 68 e 110): {written}"


def test_the_unsaved_recommended_config_can_be_activated(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    """L'elenco non salva «Consigliata»: l'id mostrato deve valere lo stesso per attivarla."""
    db.exec(delete(RoleConfig))  # type: ignore[call-overload]
    db.commit()
    url = f"{settings.API_V1_STR}/ai/configs"
    [shown] = client.get(url, headers=superuser_token_headers).json()
    done = client.post(f"{url}/{shown['id']}/activate", headers=superuser_token_headers)
    assert done.status_code == 200, done.text
    [saved] = client.get(url, headers=superuser_token_headers).json()
    assert (saved["id"], saved["active"], saved["builtin"]) == (shown["id"], True, True)
