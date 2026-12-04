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
                            "page": "https://www.acme.it/lavora", "reason": "Dati strutturati",
                            "adapter": None, "serve_js": False}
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


AGENCIES = """
adecco:
  nome: Adecco
  indirizzo: adecco.com
  categoria: Agenzie
  esito: adattatore
  adattatore: agency
manpower:
  nome: Manpower
  indirizzo: manpower.it
  categoria: Agenzie
  esito: adattatore
  adattatore: agency
vecchia:
  nome: Vecchia agenzia
  indirizzo: vecchia-agenzia.it
  categoria: Agenzie
  esito: adattatore
  adattatore: agency
  pagina: https://www.adecco.com/
inpa:
  nome: inPA
  indirizzo: inpa.gov.it
  categoria: Pubblica amministrazione
  esito: adattatore
  adattatore: inpa
solidarieta:
  nome: Corpo Europeo di Solidarietà
  indirizzo: europa.eu
  categoria: Volontariato
  esito: adattatore
  adattatore: eures
openjobmetis:
  nome: Openjobmetis
  indirizzo: openjobmetis.it
  categoria: Agenzie
  esito: adattatore
  adattatore: agency
spa:
  nome: Spa
  indirizzo: spa.it
  categoria: Generalisti
  esito: layout
  serve_js: true
"""


@pytest.fixture()
def catalog(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "user_sites.yaml").write_text(AGENCIES, encoding="utf-8")
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)


def _activate(client, headers, profile: Profile, *items: dict[str, str]):  # type: ignore[no-untyped-def]
    return client.post(f"{API}/profiles/{profile.id}/sources/activate", headers=headers,
                       json={"items": list(items), "confirmed": False})


def _agency(db: Session, profile: Profile) -> Source:
    from searchjob.jobs.sources import ensure_default_sources

    return next(s for s in ensure_default_sources(db, profile.id) if s.kind == "agency")


@pytest.mark.usefixtures("catalog")
def test_activate_selected_turns_on_the_dedicated_adapter(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile) -> None:
    rows = {s["id"]: s for s in client.get(_url(profile), headers=superuser_token_headers).json()}
    assert rows["adecco"]["adapter"] == "agency" and rows["adecco"]["source_status"] is None
    assert rows["spa"]["serve_js"] is True and rows["spa"]["adapter"] is None
    r = _activate(client, superuser_token_headers, profile,
                  {"domain": "adecco.com", "kind": "adattatore", "adapter": "agency"})
    assert r.status_code == 200 and r.json()[0]["status"] == "attiva"
    agency = db.exec(select(Source).where(Source.profile_id == profile.id, Source.kind == "agency")).one()
    db.refresh(agency)
    assert agency.status == "attiva" and agency.config["agenzie"] == ["adecco"]  # solo l'agenzia scelta
    assert str(agency.id) == r.json()[0]["source_id"]
    rows = {s["id"]: s for s in client.get(_url(profile), headers=superuser_token_headers).json()}
    assert rows["adecco"]["source_status"] == "attiva" and rows["manpower"]["source_status"] is None
    for _ in range(2):  # la stessa agenzia due volte: nessun doppione
        _activate(client, superuser_token_headers, profile, {"domain": "manpower.it", "kind": "adattatore",
                                                             "adapter": "agency"})
    db.refresh(agency)
    assert agency.config["agenzie"] == ["adecco", "manpower"]
    rows = {s["id"]: s for s in client.get(_url(profile), headers=superuser_token_headers).json()}
    assert rows["manpower"]["source_status"] == "attiva"


@pytest.mark.usefixtures("catalog")
def test_switched_off_agency_keeps_the_agencies_already_chosen(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile) -> None:
    agency = _agency(db, profile)
    agency.config = {"agenzie": ["randstad"]}  # spenta dall'utente, con un'agenzia scelta prima
    db.add(agency)
    db.commit()
    for _ in range(2):
        _activate(client, superuser_token_headers, profile,
                  {"domain": "adecco.com", "kind": "adattatore", "adapter": "agency"})
    db.refresh(agency)
    assert agency.status == "attiva" and agency.config["agenzie"] == ["randstad", "adecco"]


@pytest.mark.usefixtures("catalog")
def test_adapter_found_after_a_redirect_is_activated_from_the_saved_page(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile) -> None:
    r = _activate(client, superuser_token_headers, profile,
                  {"domain": "vecchia-agenzia.it", "kind": "adattatore", "adapter": "agency"})
    agency = _agency(db, profile)
    db.refresh(agency)
    assert r.json()[0]["status"] == "attiva" and agency.config["agenzie"] == ["adecco"]
    rows = {s["id"]: s for s in client.get(_url(profile), headers=superuser_token_headers).json()}
    assert rows["vecchia"]["source_status"] == "attiva"


@pytest.mark.usefixtures("catalog")
def test_inpa_adapter_is_turned_on(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile) -> None:
    r = _activate(client, superuser_token_headers, profile,
                  {"domain": "inpa.gov.it", "kind": "adattatore", "adapter": "inpa"})
    inpa = next(s for s in db.exec(select(Source).where(Source.profile_id == profile.id)).all() if s.kind == "inpa")
    db.refresh(inpa)
    assert r.json()[0]["status"] == "attiva" and inpa.status == "attiva"


@pytest.mark.usefixtures("catalog")
def test_adapter_already_reading_everything_is_left_as_is(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile) -> None:
    agency = _agency(db, profile)
    agency.status = "attiva"  # tutte le agenzie: nessun elenco
    db.add(agency)
    db.commit()
    r = _activate(client, superuser_token_headers, profile,
                  {"domain": "adecco.com", "kind": "adattatore", "adapter": "agency"})
    db.refresh(agency)
    assert r.json()[0]["status"] == "attiva" and "agenzie" not in agency.config


@pytest.mark.usefixtures("catalog")
@pytest.mark.parametrize("item", [{"domain": "adecco.com", "kind": "adattatore", "adapter": "inpa"},
                                  {"domain": "inpa.gov.it", "kind": "adattatore", "adapter": "agency"},
                                  {"domain": "adecco.com", "kind": "adattatore"},
                                  {"domain": "dittafinta.it", "kind": "adattatore", "adapter": "agency"},
                                  {"domain": "openjobmetis.it", "kind": "adattatore", "adapter": "agency"},
                                  {"domain": "europa.eu", "kind": "adattatore", "adapter": "eures"},
                                  {"domain": "spa.it", "kind": "adattatore", "adapter": "agency"}])
def test_adapter_must_cover_the_site(  # type: ignore[no-untyped-def]
        client, superuser_token_headers, db: Session, profile: Profile, item: dict[str, str]) -> None:
    r = _activate(client, superuser_token_headers, profile, item)
    assert r.status_code == 200 and r.json()[0]["status"] == "non_trovata"
    assert all(s.status == "disattiva" for s in db.exec(select(Source).where(Source.profile_id == profile.id)).all()
               if s.kind in ("agency", "inpa"))
