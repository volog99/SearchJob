"""«Dal tuo elenco» nella pagina Fonti (spec estrazione locale §3): l'elenco si legge, non si attiva da solo."""

from pathlib import Path

import pytest
from sqlmodel import Session, select

from searchjob.catalog import files
from searchjob.core.config import settings
from searchjob.jobs.models import Source
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR
YAML = """
acme:
  nome: Acme Lavoro
  indirizzo: www.acme.it
  categoria: Generalisti
  esito: jsonld_ats
  verificato_il: '2026-12-03'
  pagina: https://www.acme.it/lavora
  motivo: Dati strutturati
chiuso:
  nome: Sito chiuso
  indirizzo: chiuso.it
  categoria: Generalisti
  esito: null
  verificato_il: '2026-12-03'
senza:
  nome: Senza indirizzo
  indirizzo: null
  categoria: Volontariato
"""


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.is_superuser)).first()
    p = Profile(owner_id=owner.id, name="Elenco fonti")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _url(profile: Profile) -> str:
    return f"{API}/profiles/{profile.id}/sources/user-sites"


def test_lists_the_sites_with_outcome_and_the_source_already_in_use(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "user_sites.yaml").write_text(YAML, encoding="utf-8")
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    db.add(Source(profile_id=profile.id, kind="ats", status="attiva", name="Acme",
                  config={"domain": "acme.it", "url": "https://www.acme.it/"}))
    db.commit()
    r = client.get(_url(profile), headers=superuser_token_headers)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    assert rows["acme"] == {"id": "acme", "name": "Acme Lavoro", "address": "www.acme.it", "category": "Generalisti",
                            "outcome": "jsonld_ats", "checked_on": "2026-12-03", "source_status": "attiva",
                            "page": "https://www.acme.it/lavora", "reason": "Dati strutturati"}
    assert rows["chiuso"]["outcome"] is None and rows["chiuso"]["source_status"] is None
    assert rows["chiuso"]["page"] is None and rows["chiuso"]["reason"] is None  # campi facoltativi: yaml senza
    assert rows["senza"]["address"] is None and rows["senza"]["source_status"] is None
    assert db.exec(select(Source).where(Source.profile_id == profile.id)).all()[0].status == "attiva"  # nulla attivato


def test_missing_list_is_empty_and_the_route_needs_the_owner(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, normal_user_token_headers, profile: Profile, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    assert client.get(_url(profile), headers=superuser_token_headers).json() == []
    assert client.get(_url(profile)).status_code == 401
    assert client.get(_url(profile), headers=normal_user_token_headers).status_code == 404
