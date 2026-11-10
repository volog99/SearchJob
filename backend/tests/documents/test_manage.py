"""Vedere ed eliminare un documento (spec Fase 9 §1): dati collegati, eliminazione con o senza i dati."""

import uuid

import pytest
from sqlmodel import Session, select

from searchjob.companies.models import Company, Outreach
from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.cv.models import GeneratedCV
from searchjob.documents.ingest import ingest_upload, run_extract
from searchjob.documents.manage import DocumentInUse, delete_document, linked_items
from searchjob.documents.models import Document
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import Proposal
from tests.utils.docs import make_pdf


@pytest.fixture()
def profile(db: Session, tmp_path, monkeypatch) -> Profile:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Gestione")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _with_sheet(db: Session, profile: Profile, doc: Document) -> None:
    src = {"document_id": str(doc.id), "manual": False}
    profile.sheet = {"work": [{"name": "Logistica Nord", "position": "Magazziniere", "source": src},
                              {"name": "Bar Sport", "source": {"manual": True}}],
                     "skills": [{"name": "Muletto", "source": src}]}
    db.add(profile)
    db.commit()


def test_linked_items_lists_only_data_from_that_document(db: Session, profile: Profile) -> None:
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["uno"]))
    _with_sheet(db, profile, doc)
    items = linked_items(profile.sheet, doc.id)
    assert [(i["section"], i["label"]) for i in items] == [("work", "Magazziniere — Logistica Nord"),
                                                          ("skills", "Muletto")]
    assert linked_items(None, doc.id) == []  # scheda vuota: nessun errore


@pytest.mark.parametrize("keep", [True, False])
def test_delete_removes_file_proposals_and_queued_tasks(db: Session, profile: Profile, tmp_path,  # type: ignore[no-untyped-def]
                                                        keep: bool) -> None:
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["due"]))
    _with_sheet(db, profile, doc)
    db.add(Proposal(profile_id=profile.id, document_id=doc.id, patch={"op": "add", "path": "skills",
                                                                     "value": {"name": "X"}}))
    db.commit()
    path = tmp_path / doc.storage_path
    delete_document(db, doc, keep_data=keep)
    db.expire_all()
    assert db.get(Document, doc.id) is None and not path.exists()
    assert not db.exec(select(Proposal).where(Proposal.document_id == doc.id)).all()
    queued = db.exec(select(tasks.Task).where(tasks.Task.status == "queued")).all()
    assert all(t.payload.get("document_id") != str(doc.id) for t in queued)
    sheet = db.get(Profile, profile.id).sheet  # type: ignore[union-attr]
    names = [w["name"] for w in sheet["work"]]
    if keep:
        assert names == ["Logistica Nord", "Bar Sport"] and sheet["skills"][0]["name"] == "Muletto"
        assert all(w["source"].get("document_id") is None for w in sheet["work"])
    else:
        assert names == ["Bar Sport"] and sheet["skills"] == []


def test_delete_unlinks_generated_cv_and_paired_side(db: Session, profile: Profile) -> None:
    front = ingest_upload(db, profile, "fronte.pdf", make_pdf(["fronte"]))
    back = ingest_upload(db, profile, "retro.pdf", make_pdf(["retro"]))
    group = uuid.uuid4()
    for d, side in ((front, "fronte"), (back, "retro")):
        d.group_id, d.side = group, side
        db.add(d)
    cv = GeneratedCV(profile_id=profile.id, style="moderno", version=1, pdf_document_id=front.id)
    db.add(cv)
    db.commit()
    delete_document(db, front, keep_data=True)
    db.expire_all()
    assert db.get(GeneratedCV, cv.id) is None  # nessun file rimasto: la versione sparisce
    assert db.get(Document, back.id).group_id is None  # type: ignore[union-attr]


def test_delete_refused_while_a_spontaneous_application_waits_for_it(db: Session, profile: Profile) -> None:
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["tre"]))
    company = Company(profile_id=profile.id, name="Azienda Finta")
    db.add(company)
    db.commit()
    db.add(Outreach(company_id=company.id, profile_id=profile.id, cv_document_id=doc.id, status="queued"))
    db.commit()
    with pytest.raises(DocumentInUse):
        delete_document(db, doc, keep_data=True)
    assert db.get(Document, doc.id) is not None


def test_extract_writes_phase_and_progress(db: Session, profile: Profile) -> None:
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["Carrellista"]))
    assert (doc.phase, doc.progress) == ("caricato", 5)
    run_extract({"document_id": str(doc.id)})
    db.expire_all()
    done = db.get(Document, doc.id)
    assert done.phase == "analisi AI" and done.progress == 60  # type: ignore[union-attr]
