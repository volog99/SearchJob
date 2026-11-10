from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from tests.utils.user import create_random_user, user_authentication_headers
from tests.utils.utils import random_lower_string

URL = f"{settings.API_V1_STR}/profiles"


def _user_headers(client: TestClient, db: Session) -> dict[str, str]:
    password = random_lower_string()
    user = create_random_user(db)
    from searchjob import crud
    from searchjob.models import UserUpdate

    crud.update_user(session=db, db_user=user, user_in=UserUpdate(password=password))
    return user_authentication_headers(client=client, email=user.email, password=password)


def test_create_profile_only_name(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    r = client.post(URL + "/", json={"name": "Marco"}, headers=normal_user_token_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Marco" and body["sheet"] == {} and body["preferences"] == {}
    assert body["contacts"] == {} and body["apply_mode"] == "manuale"


def test_user_cannot_read_other_users_profile(client: TestClient, db: Session) -> None:
    owner = _user_headers(client, db)
    other = _user_headers(client, db)
    pid = client.post(URL + "/", json={"name": "Privato"}, headers=owner).json()["id"]
    assert client.get(f"{URL}/{pid}", headers=other).status_code == 404


def test_superuser_can_read_any_profile(client: TestClient, db: Session, superuser_token_headers: dict[str, str]) -> None:
    owner = _user_headers(client, db)
    pid = client.post(URL + "/", json={"name": "Giulia"}, headers=owner).json()["id"]
    assert client.get(f"{URL}/{pid}", headers=superuser_token_headers).status_code == 200


def test_list_returns_only_own(client: TestClient, db: Session) -> None:
    a = _user_headers(client, db)
    b = _user_headers(client, db)
    client.post(URL + "/", json={"name": "A1"}, headers=a)
    client.post(URL + "/", json={"name": "B1"}, headers=b)
    names = [p["name"] for p in client.get(URL + "/", headers=a).json()]
    assert names == ["A1"]


def test_update_and_delete_profile(client: TestClient, db: Session) -> None:
    h = _user_headers(client, db)  # utente nuovo: i nomi fissi non urtano quelli degli altri test
    client.post(URL + "/", json={"name": "Resta"}, headers=h)  # l'unico profilo non si elimina
    pid = client.post(URL + "/", json={"name": "Temp"}, headers=h).json()["id"]
    r = client.patch(f"{URL}/{pid}", json={"name": "Nuovo", "apply_mode": "approvazione"}, headers=h)
    assert r.json()["name"] == "Nuovo" and r.json()["apply_mode"] == "approvazione"
    # la conferma col nome è obbligatoria (spec 2026-11-10 §2)
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Nuovo"}, headers=h).status_code == 200
    assert client.get(f"{URL}/{pid}", headers=h).status_code == 404
