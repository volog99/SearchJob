"""Il registro delle modifiche e l'audit non salvano mai l'email dell'utente: nemmeno nel database."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.settings.models import SettingChange
from tests.settings.test_changes import _put, _rows  # noqa: F401  (assistenti condivisi)


def test_stored_who_has_no_email(client: TestClient, db: Session, superuser_token_headers: dict[str, str]) -> None:
    _put(client, superuser_token_headers, {"score_threshold": 6})
    rows = db.exec(select(SettingChange)).all()
    assert rows and all("@" not in r.who for r in rows)
    export = client.get(f"{settings.API_V1_STR}/settings/changes", headers=superuser_token_headers).text
    assert settings.FIRST_SUPERUSER not in export
