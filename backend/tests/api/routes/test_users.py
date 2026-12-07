import uuid
from collections.abc import Iterator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob import crud
from searchjob.core.config import settings
from searchjob.core.security import verify_password
from searchjob.models import User, UserCreate
from searchjob.settings.service import update_settings
from tests.utils.user import create_random_user
from tests.utils.utils import random_email, random_lower_string


def test_get_users_superuser_me(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=superuser_token_headers)
    current_user = r.json()
    assert current_user
    assert current_user["is_active"] is True
    assert current_user["is_superuser"]
    assert current_user["email"] == settings.FIRST_SUPERUSER


def test_get_users_normal_user_me(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=normal_user_token_headers)
    current_user = r.json()
    assert current_user
    assert current_user["is_active"] is True
    assert current_user["is_superuser"] is False
    assert current_user["email"] == settings.EMAIL_TEST_USER


def test_create_user_new_email(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    with (
        patch("searchjob.utils.send_email", return_value=None),
        patch("searchjob.core.config.settings.SMTP_HOST", "smtp.example.com"),
        patch("searchjob.core.config.settings.SMTP_USER", "admin@example.com"),
    ):
        username = random_email()
        password = random_lower_string()
        data = {"email": username, "password": password}
        r = client.post(
            f"{settings.API_V1_STR}/users/",
            headers=superuser_token_headers,
            json=data,
        )
        assert 200 <= r.status_code < 300
        created_user = r.json()
        user = crud.get_user_by_email(session=db, email=username)
        assert user
        assert user.email == created_user["email"]


def test_get_existing_user_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)
    user_id = user.id
    r = client.get(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=superuser_token_headers,
    )
    assert 200 <= r.status_code < 300
    api_user = r.json()
    existing_user = crud.get_user_by_email(session=db, email=username)
    assert existing_user
    assert existing_user.email == api_user["email"]


def test_get_non_existing_user_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json() == {"detail": "Utente non trovato"}


def test_get_existing_user_current_user(client: TestClient, db: Session) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)
    user_id = user.id

    login_data = {
        "username": username,
        "password": password,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = r.json()
    a_token = tokens["access_token"]
    headers = {"Authorization": f"Bearer {a_token}"}

    r = client.get(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=headers,
    )
    assert 200 <= r.status_code < 300
    api_user = r.json()
    existing_user = crud.get_user_by_email(session=db, email=username)
    assert existing_user
    assert existing_user.email == api_user["email"]


def test_get_existing_user_permissions_error(
    db: Session,
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    user = create_random_user(db)

    r = client.get(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "Non hai i permessi per questa operazione"}


def test_get_non_existing_user_permissions_error(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    user_id = uuid.uuid4()

    r = client.get(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "Non hai i permessi per questa operazione"}


def test_create_user_existing_username(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    # username = email
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    crud.create_user(session=db, user_create=user_in)
    data = {"email": username, "password": password}
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=superuser_token_headers,
        json=data,
    )
    created_user = r.json()
    assert r.status_code == 400
    assert "_id" not in created_user


def test_create_user_by_normal_user(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    username = random_email()
    password = random_lower_string()
    data = {"email": username, "password": password}
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=normal_user_token_headers,
        json=data,
    )
    assert r.status_code == 403


def test_retrieve_users(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    crud.create_user(session=db, user_create=user_in)

    username2 = random_email()
    password2 = random_lower_string()
    user_in2 = UserCreate(email=username2, password=password2)
    crud.create_user(session=db, user_create=user_in2)

    r = client.get(f"{settings.API_V1_STR}/users/", headers=superuser_token_headers)
    all_users = r.json()

    assert len(all_users["data"]) > 1
    assert "count" in all_users
    for item in all_users["data"]:
        assert "email" in item


def test_update_user_me(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    full_name = "Updated Name"
    email = random_email()
    data = {"full_name": full_name, "email": email}
    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=normal_user_token_headers,
        json=data,
    )
    assert r.status_code == 200
    updated_user = r.json()
    assert updated_user["email"] == email
    assert updated_user["full_name"] == full_name

    user_query = select(User).where(User.email == email)
    user_db = db.exec(user_query).first()
    assert user_db
    assert user_db.email == email
    assert user_db.full_name == full_name


def test_update_password_me(client: TestClient, db: Session) -> None:
    """Cambio password: il token di prima non vale più, quello restituito tiene aperta la sessione (analisi S13)."""
    email, old, new = random_email(), random_lower_string(), random_lower_string()
    user = crud.create_user(session=db, user_create=UserCreate(email=email, password=old))
    login = client.post(f"{settings.API_V1_STR}/login/access-token", data={"username": email, "password": old})
    before = {"Authorization": f"Bearer {login.json()['access_token']}"}
    r = client.patch(f"{settings.API_V1_STR}/users/me/password", headers=before,
                     json={"current_password": old, "new_password": new})
    assert r.status_code == 200 and r.json()["message"] == "Password aggiornata"
    db.refresh(user)
    assert verify_password(new, user.hashed_password)[0]
    assert client.get(f"{settings.API_V1_STR}/users/me", headers=before).status_code == 401
    after = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get(f"{settings.API_V1_STR}/users/me", headers=after).json()["email"] == email


def test_password_recovery_without_mail_is_the_same_for_everyone(client: TestClient) -> None:
    """Senza posta configurata: nessun 500 che riveli quali email sono registrate (analisi S12)."""
    with patch("searchjob.core.config.settings.SMTP_HOST", None):
        known = client.post(f"{settings.API_V1_STR}/password-recovery/{settings.FIRST_SUPERUSER}")
        unknown = client.post(f"{settings.API_V1_STR}/password-recovery/{random_email()}")
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()


def test_update_password_me_incorrect_password(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    new_password = random_lower_string()
    data = {"current_password": new_password, "new_password": new_password}
    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 400
    updated_user = r.json()
    assert updated_user["detail"] == "Password errata"


def test_update_user_me_email_exists(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)

    data = {"email": user.email}
    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=normal_user_token_headers,
        json=data,
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Esiste già un utente con questa email"


def test_update_password_me_same_password_error(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {
        "current_password": settings.FIRST_SUPERUSER_PASSWORD,
        "new_password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 400
    updated_user = r.json()
    assert (
        updated_user["detail"] == "La nuova password deve essere diversa da quella attuale"
    )


@pytest.fixture()
def open_signup(db: Session) -> Iterator[None]:
    """Registrazione aperta per la durata del test (di default è chiusa: analisi S3)."""
    update_settings(db, {"allow_signup": True})
    yield
    update_settings(db, {"allow_signup": False})


def test_signup_closed_by_default(client: TestClient, db: Session) -> None:
    update_settings(db, {"allow_signup": None})  # predefinito
    assert client.get(f"{settings.API_V1_STR}/users/signup-open").json() == {"open": False}
    email = random_email()
    r = client.post(f"{settings.API_V1_STR}/users/signup",
                    json={"email": email, "password": random_lower_string(), "full_name": "Finto"})
    assert r.status_code == 403 and "registrazione è chiusa" in r.json()["detail"]
    assert crud.get_user_by_email(session=db, email=email) is None


def test_signup_open_is_public(client: TestClient, open_signup: None) -> None:
    assert client.get(f"{settings.API_V1_STR}/users/signup-open").json() == {"open": True}


def test_only_admin_opens_signup(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    r = client.put(f"{settings.API_V1_STR}/settings/app", headers=normal_user_token_headers, json={"allow_signup": True})
    assert r.status_code == 403


def test_register_user(client: TestClient, db: Session, open_signup: None) -> None:
    username = random_email()
    password = random_lower_string()
    full_name = random_lower_string()
    data = {"email": username, "password": password, "full_name": full_name}
    r = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json=data,
    )
    assert r.status_code == 200
    created_user = r.json()
    assert created_user["email"] == username
    assert created_user["full_name"] == full_name

    user_query = select(User).where(User.email == username)
    user_db = db.exec(user_query).first()
    assert user_db
    assert user_db.email == username
    assert user_db.full_name == full_name
    verified, _ = verify_password(password, user_db.hashed_password)
    assert verified


def test_register_user_already_exists_error(client: TestClient, open_signup: None) -> None:
    password = random_lower_string()
    full_name = random_lower_string()
    data = {
        "email": settings.FIRST_SUPERUSER,
        "password": password,
        "full_name": full_name,
    }
    r = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json=data,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Esiste già un utente con questa email"


def test_update_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)

    data = {"full_name": "Updated_full_name"}
    r = client.patch(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 200
    updated_user = r.json()

    assert updated_user["full_name"] == "Updated_full_name"

    user_query = select(User).where(User.email == username)
    user_db = db.exec(user_query).first()
    db.refresh(user_db)
    assert user_db
    assert user_db.full_name == "Updated_full_name"


def test_update_user_not_exists(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {"full_name": "Updated_full_name"}
    r = client.patch(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Utente non trovato"


def test_update_user_email_exists(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)

    username2 = random_email()
    password2 = random_lower_string()
    user_in2 = UserCreate(email=username2, password=password2)
    user2 = crud.create_user(session=db, user_create=user_in2)

    data = {"email": user2.email}
    r = client.patch(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Esiste già un utente con questa email"


def test_delete_user_me(client: TestClient, db: Session) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)
    user_id = user.id

    login_data = {
        "username": username,
        "password": password,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = r.json()
    a_token = tokens["access_token"]
    headers = {"Authorization": f"Bearer {a_token}"}

    r = client.delete(
        f"{settings.API_V1_STR}/users/me",
        headers=headers,
    )
    assert r.status_code == 200
    deleted_user = r.json()
    assert deleted_user["message"] == "Utente eliminato"
    result = db.exec(select(User).where(User.id == user_id)).first()
    assert result is None

    user_query = select(User).where(User.id == user_id)
    user_db = db.execute(user_query).first()
    assert user_db is None


def test_delete_user_me_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/users/me",
        headers=superuser_token_headers,
    )
    assert r.status_code == 403
    response = r.json()
    assert response["detail"] == "L'amministratore non può eliminare il proprio account"


def test_delete_user_super_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)
    user_id = user.id
    r = client.delete(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    deleted_user = r.json()
    assert deleted_user["message"] == "Utente eliminato"
    result = db.exec(select(User).where(User.id == user_id)).first()
    assert result is None


def test_delete_user_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Utente non trovato"


def test_delete_user_current_super_user_error(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    super_user = crud.get_user_by_email(session=db, email=settings.FIRST_SUPERUSER)
    assert super_user
    user_id = super_user.id

    r = client.delete(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "L'amministratore non può eliminare il proprio account"


def test_delete_user_without_privileges(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=username, password=password)
    user = crud.create_user(session=db, user_create=user_in)

    r = client.delete(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Non hai i permessi per questa operazione"


def test_delete_user_removes_files_and_secrets(client: TestClient, db: Session,
                                               superuser_token_headers: dict[str, str]) -> None:
    """Con l'utente spariscono anche i file dei suoi profili e i suoi segreti nella cassaforte (analisi S9)."""
    from searchjob.ai.models import ProviderConnection
    from searchjob.applications.models import MailAccount
    from searchjob.connectors.models import Connector
    from searchjob.core import files
    from searchjob.core.vault import vault
    from searchjob.profiles.models import Profile

    vault.reset()
    vault.setup("password-test")
    try:
        user = crud.create_user(session=db, user_create=UserCreate(email=random_email(), password=random_lower_string()))
        profile = Profile(owner_id=user.id, name="Da eliminare")
        connector = Connector(owner_id=user.id, name="finto", transport="http", url="https://mcp.esempio-finto.it")
        address = f"{uuid.uuid4().hex[:12]}@esempio-finto.it"
        mail = MailAccount(address=address, owner_id=user.id, smtp_host="smtp.esempio-finto.it")
        ai = ProviderConnection(kind="api", provider="anthropic", label="sua", owner_id=user.id,
                                secret_name=f"ai:{uuid.uuid4().hex}")
        db.add_all([profile, connector, mail, ai])
        db.commit()
        files.save_file(f"{profile.id}/carta.txt", b"documento finto", encrypted=False)
        names = [f"l68:{profile.id}", f"connector:{connector.id}", f"smtp:{address}", ai.secret_name]
        for name in names:
            vault.put_secret(name, "segreto-finto")
        r = client.delete(f"{settings.API_V1_STR}/users/{user.id}", headers=superuser_token_headers)
        assert r.status_code == 200
        assert not files._safe_path(str(profile.id)).exists()
        assert [n for n in names if vault.has_secret(n)] == []
    finally:
        vault.reset()


def test_formato_date_per_utente(
    client: TestClient, normal_user_token_headers: dict[str, str],
    superuser_token_headers: dict[str, str]
) -> None:
    url = f"{settings.API_V1_STR}/users/me"
    assert client.get(url, headers=normal_user_token_headers).json()["date_format"] == "numerico"  # di serie
    r = client.patch(url, headers=normal_user_token_headers, json={"date_format": "iso"})
    assert r.status_code == 200 and r.json()["date_format"] == "iso"
    assert client.get(url, headers=superuser_token_headers).json()["date_format"] == "numerico"  # un altro utente: non cambia
    assert client.patch(url, headers=normal_user_token_headers, json={"date_format": "strano"}).status_code == 422
    r = client.patch(url, headers=normal_user_token_headers, json={"date_format": None})  # null: nessun 500
    assert r.status_code == 200 and r.json()["date_format"] == "iso"
    assert client.patch(url, headers=normal_user_token_headers, json={"full_name": "Solo il nome"}).json()["date_format"] == "iso"
    client.patch(url, headers=normal_user_token_headers, json={"date_format": "numerico"})  # ripristino
