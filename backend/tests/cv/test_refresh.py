"""CV sempre aggiornato (spec Fase 9 §4): impronta della scheda, aggiornamento da solo, ultime 5 versioni."""

import pytest
from sqlmodel import Session, select

from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.cv.models import GeneratedCV
from searchjob.cv.refresh import KEEP_VERSIONS, cv_status, run_refresh, sheet_hash
from searchjob.cv.render import generate_cv
from searchjob.documents.models import Document
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet

SHEET = {"basics": {"name": "Marco Bianchi"}, "work": [{"name": "Logistica Nord", "position": "Carrellista"}]}


@pytest.fixture()
def profile(db: Session, tmp_path, monkeypatch) -> Profile:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Aggiornato", sheet=SHEET)  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _change(db: Session, profile: Profile, skill: str) -> None:
    profile.sheet = {**(profile.sheet or {}), "skills": [*((profile.sheet or {}).get("skills") or []), {"name": skill}]}
    db.add(profile)
    db.commit()


def test_hash_ignores_where_the_data_came_from() -> None:
    plain = Sheet.model_validate(SHEET)
    sourced = Sheet.model_validate({**SHEET, "work": [{**SHEET["work"][0], "source": {"manual": True}}]})
    assert sheet_hash(plain) == sheet_hash(sourced)


def test_status_says_outdated_after_a_change(db: Session, profile: Profile) -> None:
    assert cv_status(db, profile) == {"cv": None, "outdated": False}  # mai generato: niente da aggiornare
    cv = generate_cv(db, profile, "europass")
    assert cv.sheet_hash and cv_status(db, profile)["outdated"] is False
    _change(db, profile, "Muletto")
    assert cv_status(db, profile)["outdated"] is True


def test_refresh_regenerates_in_the_same_style_only_when_needed(db: Session, profile: Profile) -> None:
    generate_cv(db, profile, "europass")
    assert run_refresh({"profile_id": str(profile.id)}) == {"skipped": "già aggiornato"}
    _change(db, profile, "Muletto")
    result = run_refresh({"profile_id": str(profile.id)})
    db.expire_all()
    latest = cv_status(db, profile)
    assert result["version"] == 2 and latest["cv"].style == "europass" and latest["outdated"] is False


def test_refresh_without_any_cv_does_nothing(db: Session, profile: Profile) -> None:
    assert run_refresh({"profile_id": str(profile.id)}) == {"skipped": "nessun CV generato"}


def test_only_the_last_versions_are_kept(db: Session, profile: Profile) -> None:
    for i in range(KEEP_VERSIONS + 2):
        _change(db, profile, f"Competenza {i}")
        generate_cv(db, profile, "moderno")
    tasks.run_pending(ignore_schedule=True)
    db.expire_all()
    left = db.exec(select(GeneratedCV).where(GeneratedCV.profile_id == profile.id)).all()
    assert sorted(c.version for c in left) == list(range(3, KEEP_VERSIONS + 3))
    docs = db.exec(select(Document).where(Document.profile_id == profile.id)).all()
    assert len(docs) == 2 * KEEP_VERSIONS  # PDF e DOCX delle versioni rimaste, nient'altro


def test_accepting_data_queues_the_cv_refresh(db: Session, profile: Profile) -> None:
    from searchjob.profiles.proposals import Proposal, accept_proposal

    proposal = Proposal(profile_id=profile.id, patch={"op": "add", "path": "skills", "value": {"name": "Muletto"}})
    db.add(proposal)
    db.commit()
    accept_proposal(db, proposal)
    queued = db.exec(select(tasks.Task).where(tasks.Task.kind == "cv.refresh", tasks.Task.status == "queued")).all()
    assert any(t.payload == {"profile_id": str(profile.id)} for t in queued)


def _company_draft(db: Session, profile: Profile, cv: GeneratedCV, status: str = "draft") -> None:
    from searchjob.companies.models import Company, Outreach

    company = Company(profile_id=profile.id, name="Azienda Finta")
    db.add(company)
    db.commit()
    db.add(Outreach(company_id=company.id, profile_id=profile.id, cv_document_id=cv.pdf_document_id, status=status))
    db.commit()


def test_company_cv_is_not_a_general_cv(db: Session, profile: Profile) -> None:
    general = generate_cv(db, profile, "moderno")
    sector = generate_cv(db, profile, "moderno", purpose="azienda")
    assert sector.purpose == "azienda" and cv_status(db, profile)["cv"].id == general.id
    for i in range(KEEP_VERSIONS + 1):  # le versioni generali non cancellano il CV adattato all'azienda
        _change(db, profile, f"Altro {i}")
        generate_cv(db, profile, "moderno")
    db.expire_all()
    assert db.get(GeneratedCV, sector.id) is not None


def test_prune_keeps_a_cv_of_a_draft_spontaneous_application(db: Session, profile: Profile) -> None:
    first = generate_cv(db, profile, "moderno")
    _company_draft(db, profile, first)
    for i in range(KEEP_VERSIONS + 1):
        _change(db, profile, f"Nuovo {i}")
        generate_cv(db, profile, "moderno")
    db.expire_all()
    assert db.get(Document, first.pdf_document_id) is not None  # ancora allegato a una bozza


def test_delete_refused_for_a_draft_spontaneous_application(db: Session, profile: Profile) -> None:
    from searchjob.documents.manage import DocumentInUse, delete_document

    cv = generate_cv(db, profile, "moderno")
    _company_draft(db, profile, cv, status="intervento")
    with pytest.raises(DocumentInUse):
        delete_document(db, db.get(Document, cv.pdf_document_id), keep_data=True)  # type: ignore[arg-type]
