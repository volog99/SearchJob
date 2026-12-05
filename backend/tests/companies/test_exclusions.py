import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application
from searchjob.companies.exclusions import block, excluded, save_companies
from searchjob.companies.models import (
    Company,
    CompanyCandidate,
    CompanyContact,
    Outreach,
)
from searchjob.companies.service import company_contacts
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

NOW = datetime(2026, 11, 9, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Escl {uuid.uuid4().hex[:12]}",
                sheet={"work": [{"name": "Vecchio Datore S.p.A.", "position": "Magazziniere"}]},
                preferences={"companies_excluded": ["Azienda Antipatica"]})
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _company(db: Session, profile: Profile, name: str, domain: str | None = None) -> Company:
    [company] = save_companies(db, profile, [CompanyCandidate(name=name, domain=domain, found_by=["web"])])
    return company


def test_clean_company_not_excluded(db: Session, profile: Profile) -> None:
    assert excluded(db, profile, _company(db, profile, "Ditta Nuova", "dittanuova.it"), now=NOW) is None


def test_former_employer_and_blacklist(db: Session, profile: Profile) -> None:
    assert "datore" in (excluded(db, profile, _company(db, profile, "VECCHIO DATORE SPA"), now=NOW) or "")
    assert "preferenze" in (excluded(db, profile, _company(db, profile, "Azienda Antipatica srl"), now=NOW) or "")


def test_contacted_less_than_six_months_ago(db: Session, profile: Profile) -> None:
    company = _company(db, profile, "Ditta Contattata", "contattata.it")
    db.add(Outreach(company_id=company.id, profile_id=profile.id, channel="email", status="sent",
                    sent_at=NOW - timedelta(days=60)))
    db.commit()
    assert "Contattata" in (excluded(db, profile, company, now=NOW) or "")
    assert excluded(db, profile, company, now=NOW + timedelta(days=200)) is None


def test_already_applied_to_their_job(db: Session, profile: Profile) -> None:
    job = Job(profile_id=profile.id, url="https://www.lavoro-annuncio.it/j/1",
              data={"title": "Magazziniere", "company": "Ditta Annuncio S.r.l."})
    db.add(job)
    db.commit()
    db.add(Application(profile_id=profile.id, job_id=job.id, channel="email", status="inviata"))
    db.commit()
    assert "annuncio" in (excluded(db, profile, _company(db, profile, "Ditta Annuncio"), now=NOW) or "")


def test_blocked_never_comes_back(db: Session, profile: Profile) -> None:
    company = _company(db, profile, "Ditta Bloccata S.r.l.", "bloccata.it")
    block(db, profile, company, "do_not_contact")
    db.delete(company)  # anche se l'azienda viene tolta e ritrovata
    db.commit()
    again = _company(db, profile, "DITTA BLOCCATA", "bloccata.it")
    assert "non contattare" in (excluded(db, profile, again, now=NOW) or "").lower()
    other_domain = _company(db, profile, "Ditta Bloccata", None)
    assert excluded(db, profile, other_domain, now=NOW)


def test_save_merges_existing(db: Session, profile: Profile) -> None:
    first = _company(db, profile, "Ditta Unica", "unica.it")
    [second] = save_companies(db, profile, [CompanyCandidate(name="Ditta Unica S.r.l.", domain="unica.it",
                                                             address="Via Roma 1", found_by=["osm"])])
    assert second.id == first.id and set(second.found_by) == {"web", "osm"} and second.address == "Via Roma 1"


def test_contacts_from_site(db: Session, profile: Profile) -> None:
    company = _company(db, profile, "Ditta Sito", "dittasito.it")
    pages = {"https://dittasito.it/": '<a href="/lavora-con-noi">Lavora con noi</a>',
             "https://dittasito.it/lavora-con-noi": "Candidature a hr@dittasito.it"}
    saved = company_contacts(db, company, fetch=lambda url: pages.get(url, ""))
    assert [c.value for c in saved] == ["hr@dittasito.it"]
    assert db.exec(select(CompanyContact).where(CompanyContact.company_id == company.id)).all()


def test_reputation_needs_confirmation(client, superuser_token_headers: dict[str, str], db: Session,  # noqa: ANN001
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core.config import settings
    from searchjob.jobs import reputation as rep_mod
    from searchjob.jobs.reviews import Review

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Rep {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    company = _company(db, p, "Ditta Recensita", f"recensita-{uuid.uuid4().hex[:12]}.it")
    reviews = [Review(domain=company.domain or "", origin_site="forum.it", url=f"https://forum.it/{i}",
                      excerpt=f"Opinione diversa numero {i} {uuid.uuid4().hex}") for i in range(6)]
    monkeypatch.setattr(rep_mod, "_default_collect", lambda session: lambda d: reviews)
    fake = FakeProvider([json.dumps({"is_job_listing": False, "reason": "x"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    r = client.post(f"{settings.API_V1_STR}/profiles/{p.id}/companies/reputation", headers=superuser_token_headers,
                    json={"company_ids": [str(company.id)]})
    assert r.status_code == 409 and fake.calls == []


def test_api_find_needs_sector_or_list(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Api {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    url = f"{settings.API_V1_STR}/profiles/{p.id}/companies/find"
    r = client.post(url, headers=superuser_token_headers, json={})
    assert r.status_code == 422 and "settore" in r.json()["detail"]
    r = client.post(url, headers=superuser_token_headers, json={"elenco": "Ditta A, www.dittaa.it\nDitta B"})
    names = sorted(c["company"]["name"] for c in r.json()["companies"])
    assert r.status_code == 200 and names == ["Ditta A", "Ditta B"]
    company_id = r.json()["companies"][0]["company"]["id"]
    r = client.post(f"{settings.API_V1_STR}/companies/{company_id}/block", headers=superuser_token_headers,
                    json={"reason": "do_not_contact"})
    listed = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/companies", headers=superuser_token_headers).json()
    assert any(c["excluded"] for c in listed)
