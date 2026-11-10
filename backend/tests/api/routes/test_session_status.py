"""Sessione non valida = 401 (l'interfaccia esce); permessi insufficienti = 403 (resta dentro)."""

import uuid
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.core.security import create_access_token
from tests.utils.user import create_random_user

ME = f"{settings.API_V1_STR}/users/me"


def test_token_non_valido_risponde_401(client: TestClient) -> None:
    r = client.get(ME, headers={"Authorization": "Bearer non-un-token"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Sessione non valida: accedi di nuovo"


def test_token_scaduto_risponde_401(client: TestClient) -> None:
    token = create_access_token(str(uuid.uuid4()), timedelta(minutes=-1))
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_token_di_utente_cancellato_risponde_401(client: TestClient) -> None:
    token = create_access_token(str(uuid.uuid4()), timedelta(minutes=5))
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_permessi_insufficienti_restano_403(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/", headers=normal_user_token_headers)
    assert r.status_code == 403


def test_utente_disattivato_risponde_401(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    token = create_access_token(str(user.id), timedelta(minutes=5))
    user.is_active = False
    db.add(user)
    db.commit()
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
