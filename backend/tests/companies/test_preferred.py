"""Contratto delle aziende preferite: finché la funzione manca, nessuna azienda è preferita (ritorno prudente)."""

import uuid

from sqlmodel import Session, select

from searchjob.companies.models import Company
from searchjob.companies.preferred import preferred
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.models import Profile


def test_empty_profile_has_no_preferred_company(db: Session) -> None:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Preferite {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    assert preferred(db, p, Company(profile_id=p.id, name="Ditta Finta", name_norm="ditta finta")) is False
