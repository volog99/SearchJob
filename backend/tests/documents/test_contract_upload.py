"""Documento caricato da «Leggi il contratto» (spec Funzioni prima del collaudo §2.4): si legge il testo ma il
Lettore di documenti non parte (nessuna seconda chiamata AI, nessuna proposta per la scheda); un documento
d'identità caricato da lì segue comunque l'archiviazione dell'identità, senza AI."""

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.documents import ingest
from searchjob.documents.ingest import ingest_upload
from searchjob.documents.models import Document
from searchjob.models import User
from searchjob.profiles import proposals
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import Proposal
from tests.utils.docs import make_pdf


@pytest.fixture()
def profile(db: Session, tmp_path, monkeypatch) -> Profile:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Contratto")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@pytest.fixture()
def submitted(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    kinds: list[str] = []
    real_submit = tasks.submit
    monkeypatch.setattr(tasks, "submit", lambda kind, payload, **kw: (kinds.append(kind),
                                                                       real_submit(kind, payload, **kw))[1])
    return kinds


def test_contract_upload_is_read_but_never_analyzed(db: Session, profile: Profile, submitted: list[str]) -> None:
    doc = ingest_upload(db, profile, "offerta.pdf", make_pdf(["PROPOSTA DI ASSUNZIONE", "Periodo di prova 3 mesi"]),
                        purpose="contratto")
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.purpose == "contratto" and doc.status == "testo_estratto" and "prova" in (doc.text or "")
    assert (doc.phase, doc.progress) == ("fatto", 100)
    assert "document.analyze" not in submitted
    assert db.exec(select(Proposal).where(Proposal.document_id == doc.id)).first() is None


def test_analysis_job_skips_a_contract_document(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    doc = Document(profile_id=profile.id, sha256="c" * 64, original_name="offerta.pdf", storage_path="x",
                   status="testo_estratto", text="PROPOSTA DI ASSUNZIONE", purpose="contratto")
    db.add(doc)
    db.commit()
    monkeypatch.setattr(proposals, "run_role", lambda *a, **k: pytest.fail("nessuna AI per un contratto"))
    assert proposals.run_analyze({"document_id": str(doc.id)}) == {"skipped": True}


def test_identity_uploaded_as_contract_is_archived_without_ai(db: Session, profile: Profile,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(proposals, "run_role", lambda *a, **k: pytest.fail("nessuna AI per l'identità"))
    lines = ["REPUBBLICA ITALIANA", "CARTA DI IDENTITA", "Cognome FINTI Nome GIULIA"]
    doc = ingest_upload(db, profile, "carta.pdf", make_pdf(lines), purpose="contratto")
    tasks.run_pending(ignore_schedule=True)  # lettura del testo
    tasks.run_pending(ignore_schedule=True)  # archiviazione dell'identità
    db.refresh(doc)
    assert doc.text is None and doc.category == "identita"


def test_doubtful_contract_does_not_stop_for_the_analyst(db: Session, profile: Profile) -> None:
    """Nel dubbio l'archivio chiede la conferma per l'Analista; un contratto la chiede solo alla lettura."""
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fields = {"profile_id": profile.id, "original_name": "foto.jpg", "storage_path": "x", "status": "testo_estratto",
              "text": "il periodo di prova e di 3 mesi", "read_method": "ocr", "ocr_confidence": 30.0}
    archive = Document(sha256="d" * 64, **fields)
    upload = Document(sha256="e" * 64, purpose="contratto", **fields)
    assert ingest._waits_for_consent(db, archive, None) is not None
    assert ingest._waits_for_consent(db, upload, None) is None
