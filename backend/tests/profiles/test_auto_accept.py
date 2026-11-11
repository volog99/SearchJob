"""Proposte automatiche (spec Fase 9 §2): i dati senza conflitto entrano da soli, annullabili;
conflitti e dati personali sensibili restano da confermare; i doppioni non si ripetono."""

import json

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.documents.ingest import ingest_upload
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles import auto_accept
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import Proposal
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_pdf

ANSWER = json.dumps({"doc_type": "CV", "category": "lavoro", "expiry": None, "patches": [
    {"op": "add", "path": "skills", "value": {"name": "Muletto"}},  # nuova: entra da sola
    {"op": "add", "path": "work", "value": {"name": "Logistica Nord", "position": "Magazziniere"}},  # conflitto
    {"op": "add", "path": "languages", "value": {"language": "Inglese", "fluency": "B1"}},  # doppione
    {"op": "update", "path": "basics", "value": {"name": "Marco Bianchi", "phone": "3330000000"}},  # sensibile
    {"op": "update", "path": "basics", "value": {"label": "Carrellista"}}]})  # dati personali non sensibili


@pytest.fixture()
def profile(db: Session, tmp_path, monkeypatch) -> Profile:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    for table in (AiCall, RoleSetting, ProviderConnection, Proposal):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Auto", sheet={  # type: ignore[union-attr]
        "work": [{"name": "Logistica Nord", "position": "Carrellista", "source": {"manual": True}}],
        "languages": [{"language": "Inglese", "fluency": "B1", "source": {"manual": True}}]})
    db.add(p)
    db.commit()
    db.refresh(p)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([ANSWER] * 3))
    return p


def _analyze(db: Session, profile: Profile) -> dict[str, list[Proposal]]:
    ingest_upload(db, profile, "cv.pdf", make_pdf(["Marco Bianchi", "Magazziniere"]))
    tasks.run_pending(ignore_schedule=True)  # lettura del testo
    tasks.run_pending(ignore_schedule=True)  # analisi
    db.expire_all()
    out: dict[str, list[Proposal]] = {}
    for p in db.exec(select(Proposal).where(Proposal.profile_id == profile.id)).all():
        out.setdefault(p.status, []).append(p)
    return out


def test_only_safe_proposals_enter_by_themselves(db: Session, profile: Profile) -> None:
    by_status = _analyze(db, profile)
    assert sorted(p.patch["path"] for p in by_status["automatica"]) == ["basics", "skills"]
    assert sorted(p.patch["path"] for p in by_status["in_attesa"]) == ["basics", "work"]
    assert [p.patch["path"] for p in by_status["doppione"]] == ["languages"]
    sheet = db.get(Profile, profile.id).sheet  # type: ignore[union-attr]
    assert [s["name"] for s in sheet["skills"]] == ["Muletto"] and sheet["basics"]["label"] == "Carrellista"
    assert len(sheet["languages"]) == 1 and sheet["basics"].get("name") is None
    note = db.exec(select(Notification).where(Notification.profile_id == profile.id)).all()[-1]
    assert note.title == "Documento analizzato: «cv.pdf», 2 dati aggiunti, 2 da confermare"


def test_undo_removes_the_added_item_and_restores_basics(db: Session, profile: Profile) -> None:
    autos = {p.patch["path"]: p for p in _analyze(db, profile)["automatica"]}
    auto_accept.undo(db, autos["skills"])
    auto_accept.undo(db, autos["basics"])
    db.expire_all()
    sheet = db.get(Profile, profile.id).sheet  # type: ignore[union-attr]
    assert sheet["skills"] == [] and sheet["basics"].get("label") is None
    assert {db.get(Proposal, p.id).status for p in autos.values()} == {"annullata"}  # type: ignore[union-attr]


def test_setting_off_keeps_everything_to_confirm(db: Session, profile: Profile, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(auto_accept, "enabled", lambda session: False)
    by_status = _analyze(db, profile)
    assert set(by_status) == {"in_attesa"} and len(by_status["in_attesa"]) == 5


def test_each_analyzed_document_gets_its_notification(db: Session, profile: Profile, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(auto_accept, "enabled", lambda session: False)  # stessi numeri per i due documenti
    for name in ("cv.pdf", "attestato.pdf"):
        ingest_upload(db, profile, name, make_pdf([name, "Magazziniere"]))
        tasks.run_pending(ignore_schedule=True)
        tasks.run_pending(ignore_schedule=True)
    db.expire_all()
    titles = [n.title for n in db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                                  Notification.kind == "documento")).all()]
    assert len(titles) == 2 and any("attestato.pdf" in t for t in titles)


def test_undo_keeps_later_edits_to_other_keys(db: Session, profile: Profile) -> None:
    """B6: «Annulla» rimette solo le chiavi toccate dalla proposta, non le correzioni fatte dopo."""
    autos = {p.patch["path"]: p for p in _analyze(db, profile)["automatica"]}
    row = db.get(Profile, profile.id)
    row.sheet = {**row.sheet, "basics": {**row.sheet["basics"], "email": "nuova@finta.it", "summary": "Scritto dopo"}}  # type: ignore[union-attr]
    db.add(row)
    db.commit()
    auto_accept.undo(db, autos["basics"])
    db.expire_all()
    basics = db.get(Profile, profile.id).sheet["basics"]  # type: ignore[union-attr]
    assert basics.get("label") is None and basics["email"] == "nuova@finta.it" and basics["summary"] == "Scritto dopo"


def test_update_on_list_path_rejected_analysis_goes_on(db: Session, profile: Profile, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """B7: una patch `update` su un elenco intero non azzera l'elenco né blocca l'analisi."""
    answer = json.dumps({"doc_type": "CV", "category": "lavoro", "expiry": None, "patches": [
        {"op": "update", "path": "work", "value": {"name": "Altro"}},
        {"op": "update", "path": "skills", "value": {"value": []}},
        {"op": "add", "path": "skills", "value": {"name": "Muletto"}}]})
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([answer] * 3))
    _analyze(db, profile)
    sheet = db.get(Profile, profile.id).sheet  # type: ignore[union-attr]
    assert [w["name"] for w in sheet["work"]] == ["Logistica Nord"] and [s["name"] for s in sheet["skills"]] == ["Muletto"]


def test_patch_model_rejects_update_on_whole_list() -> None:
    from pydantic import ValidationError

    from searchjob.profiles.sheet import Patch

    with pytest.raises(ValidationError):
        Patch(op="update", path="skills", value={"value": []})
    assert Patch(op="update", path="skills/0", value={"name": "x"}).path == "skills/0"
