"""Aziende preferite del capo (spec dell'invio §6.6): riconoscimento del nome, elenco via API, cancellazione."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.companies.models import Company, CompanyPreferred
from searchjob.companies.preferred import add, preferred
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.delete import delete_profile
from searchjob.profiles.models import Profile


def _profile(db: Session, owner: User | None = None) -> Profile:
    owner = owner or db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Preferite {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _company(p: Profile, name: str, norm: str, domain: str | None = None) -> Company:
    return Company(profile_id=p.id, name=name, name_norm=norm, domain=domain)


def _rows(db: Session, profile_id: uuid.UUID) -> list[CompanyPreferred]:
    db.expire_all()
    return list(db.exec(select(CompanyPreferred).where(CompanyPreferred.profile_id == profile_id)))


def test_empty_profile_has_no_preferred_company(db: Session) -> None:
    p = _profile(db)
    assert preferred(db, p, _company(p, "Ditta Finta", "ditta finta")) is False


def test_same_name_recognition_as_excluded(db: Session) -> None:
    p = _profile(db)
    add(db, p, name="Ditta Finta S.p.A.")
    assert preferred(db, p, _company(p, "DITTA FINTA srl", "ditta finta"))
    assert not preferred(db, p, _company(p, "Officine Inventate", "officine inventate"))  # falso positivo
    assert not preferred(db, p, _company(p, "", ""))  # nome vuoto: non è preferita
    assert not preferred(db, _profile(db), _company(p, "Ditta Finta", "ditta finta"))  # altro profilo


def test_domain_decides_when_both_have_it(db: Session) -> None:
    p = _profile(db)
    saved = _company(p, "Ditta Finta", "ditta finta", "ditta-finta.example")
    db.add(saved)
    db.commit()
    add(db, p, company=saved)
    assert preferred(db, p, _company(p, "Altro nome", "altro nome", "ditta-finta.example"))
    assert not preferred(db, p, _company(p, "Ditta Finta", "ditta finta", "omonima.example"))


def test_api_add_list_remove(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    p = _profile(db)
    base = f"{settings.API_V1_STR}/profiles/{p.id}/companies/preferred"
    h = superuser_token_headers
    assert client.get(base, headers=h).json() == []
    first = client.post(base, headers=h, json={"name": "Ditta Finta"})
    assert first.status_code == 200
    again = client.post(base, headers=h, json={"name": "ditta finta srl"})
    assert again.json()["id"] == first.json()["id"] and len(client.get(base, headers=h).json()) == 1
    for body in ({}, {"name": "  "}):
        assert client.post(base, headers=h, json=body).status_code == 422
    saved = _company(p, "Officine Inventate", "officine inventate")
    db.add(saved)
    db.commit()
    assert client.post(base, headers=h, json={"company_id": str(saved.id)}).json()["name"] == "Officine Inventate"
    foreign = _company(_profile(db), "Altrui", "altrui")
    db.add(foreign)
    db.commit()
    assert client.post(base, headers=h, json={"company_id": str(foreign.id)}).status_code == 404
    url = f"{settings.API_V1_STR}/companies/preferred/{first.json()['id']}"
    assert client.delete(url, headers=h).status_code == 200
    assert [r["name"] for r in client.get(base, headers=h).json()] == ["Officine Inventate"]
    assert client.delete(url, headers=h).status_code == 404


def test_deleted_with_the_profile(db: Session) -> None:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    _profile(db, owner)
    p = _profile(db, owner)
    add(db, p, name="Ditta Finta")
    pid = p.id
    delete_profile(db, p, p.name)
    assert _rows(db, pid) == []


def test_deleted_with_the_user(db: Session, client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    user = User(email=f"finto-{uuid.uuid4().hex[:12]}@example.com", hashed_password="x")
    db.add(user)
    db.commit()
    p = _profile(db, user)
    add(db, p, name="Ditta Finta")
    pid = p.id
    assert client.delete(f"{settings.API_V1_STR}/users/{user.id}", headers=superuser_token_headers).status_code == 200
    assert _rows(db, pid) == []
