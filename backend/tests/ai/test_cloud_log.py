"""F55: ogni invio al cloud lascia nel registro chi l'ha ricevuto, cosa, se c'era un'immagine e quanti dati sostituiti."""

import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlmodel import select

from searchjob.ai.models import AiCall
from searchjob.core.config import settings
from searchjob.privacy.destination import Consent, Data
from tests.ai.test_runner import env  # noqa: F401  (fixture condivisa)
from tests.ai.test_runner_policy import JPEG, _call, _cloud, _local

API = f"{settings.API_V1_STR}/ai/cloud-log"


def test_cloud_call_is_logged_with_destination_subject_and_replaced_data(env: dict[str, Any]) -> None:  # noqa: F811
    _cloud(env)
    _call(env, {"testo": "Sono Marco Bianchi, marco.bianchi@example.com, 333 1234567"})
    [row] = env["db"].exec(select(AiCall)).all()
    assert row.cloud is True and row.subject == "testo" and row.destination == "cloud"
    assert row.pii_count >= 1


def test_local_call_is_not_marked_as_cloud(env: dict[str, Any]) -> None:  # noqa: F811
    _local(env)
    _call(env)
    [row] = env["db"].exec(select(AiCall)).all()
    assert row.cloud is False and row.pii_count == 0


def test_image_is_declared(env: dict[str, Any]) -> None:  # noqa: F811
    _cloud(env)
    doc = uuid.uuid4()
    _call(env, {"testo_ocr": "Attestato"}, images=[JPEG], data=Data.PERSONAL_IMAGE, document_id=doc,
          consents=(Consent("immagine", doc),))
    [row] = env["db"].exec(select(AiCall)).all()
    assert row.cloud is True and row.subject == "testo e immagine"


def test_log_route_lists_only_the_cloud_calls_of_the_user_and_never_the_text(
        env: dict[str, Any], client: TestClient, superuser_token_headers: dict[str, str]) -> None:  # noqa: F811
    _cloud(env)
    _call(env, {"testo": "Sono Marco Bianchi"})
    rows = client.get(API, headers=superuser_token_headers).json()
    assert len(rows) == 1 and set(rows[0]) == {"at", "destination", "what", "subject", "pii_count", "ok"}
    assert rows[0]["what"] == "Prova" or rows[0]["what"]
    assert "Bianchi" not in str(rows)


def test_log_route_does_not_show_calls_of_other_users(env: dict[str, Any], client: TestClient,  # noqa: F811
                                                      normal_user_token_headers: dict[str, str]) -> None:
    _cloud(env)
    _call(env)  # il profilo di prova è del primo utente, non dell'utente normale
    assert client.get(API, headers=normal_user_token_headers).json() == []


def test_each_user_sees_only_the_sends_of_their_own_profiles(
        env: dict[str, Any], client: TestClient, superuser_token_headers: dict[str, str],  # noqa: F811
        normal_user_token_headers: dict[str, str]) -> None:
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    db = env["db"]
    other = db.exec(select(User).where(User.email == settings.EMAIL_TEST_USER)).one()
    mine = Profile(owner_id=other.id, name="Altro")
    db.add(mine)
    db.commit()
    db.add(AiCall(role="prova", model="m", profile_id=env["profile"].id, cloud=True, destination="primo", subject="testo"))
    db.add(AiCall(role="prova", model="m", profile_id=mine.id, cloud=True, destination="secondo", subject="testo"))
    db.commit()
    first = client.get(API, headers=superuser_token_headers).json()
    second = client.get(API, headers=normal_user_token_headers).json()
    assert [r["destination"] for r in first] == ["primo"]
    assert [r["destination"] for r in second] == ["secondo"]
