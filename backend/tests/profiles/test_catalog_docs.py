"""Catalogo dei documenti all'analisi (spec Fase 11 §B): tipo riconosciuto sul PC, dati sanitari, fronte/retro."""

import json
from datetime import date

import pytest
from sqlmodel import Session, delete

from searchjob.ai.models import ProviderConnection
from searchjob.core import tasks
from searchjob.documents.ingest import ingest_upload
from searchjob.documents.models import Document
from searchjob.profiles.models import Profile
from tests.documents.test_classify import HEALTH_CASES
from tests.profiles.test_proposals import setup  # noqa: F401  (fixture condivisa)
from tests.utils.docs import make_pdf

MRZ = "C<ITACA00000AA0<<<<<<<<<<<<<<<"


def _analyzed(db: Session, profile: Profile, name: str, lines: list[str]) -> Document:
    doc = ingest_upload(db, profile, name, make_pdf(lines))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    return doc


def test_health_document_is_analyzed_with_its_type(db: Session, setup) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """La Salute si analizza come gli altri (spec Provider AI liberi, decisione 4): al cloud pseudonimizzata."""
    profile, fake = setup
    doc = _analyzed(db, profile, "verbale.pdf", ["VERBALE DI ACCERTAMENTO", "Commissione medica invalidita civile",
                                                 "Percentuale 67% ai sensi della L. 68/99"])
    assert len(fake.calls) == 1
    assert (doc.category, doc.doc_type, doc.status) == ("salute", "Verbale di invalidità / L. 68/99", "analizzato")
    assert (doc.archive_name or "").startswith("Salute_")


def test_recognized_type_wins_over_ai_and_is_passed_as_hint(db: Session, setup) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    profile, fake = setup  # l'AI finta risponde «CV / lavoro»
    doc = _analyzed(db, profile, "busta.pdf", ["CEDOLINO PAGA Marzo 2025", "Qualifica Carrellista Livello 4",
                                               "Retribuzione 1.850,00 Trattenute 412,00", "Netto in busta 1.438,00"])
    assert (doc.category, doc.doc_type) == ("previdenza", "Cedolino paga")
    assert json.loads(fake.calls[0]["messages"][0]["content"])["tipo_riconosciuto"] == "Cedolino paga"


def test_expiry_read_from_text(db: Session, setup) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    profile, _ = setup
    doc = _analyzed(db, profile, "attestato.pdf", ["ATTESTATO DI ABILITAZIONE", "Conduzione carrelli elevatori",
                                                   "Data di scadenza: 15/05/2026"])
    assert doc.category == "formazione" and doc.expiry == date(2026, 5, 15)


def test_recognized_type_kept_when_ai_unavailable(db: Session, setup) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    profile, _ = setup
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    doc = _analyzed(db, profile, "cu.pdf", ["CERTIFICAZIONE UNICA 2025", "Dati del sostituto d'imposta",
                                            "Redditi di lavoro dipendente"])
    assert (doc.category, doc.doc_type, doc.status) == ("previdenza", "Certificazione Unica", "da_verificare")


def test_identity_front_and_back_paired_automatically(db: Session, setup) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    profile, fake = setup
    front = _analyzed(db, profile, "ci1.pdf", ["REPUBBLICA ITALIANA", "CARTA D'IDENTITA'", "Cognome BIANCHI",
                                               "Nome MARCO", "Comune di Bergamo"])
    back = _analyzed(db, profile, "ci2.pdf", ["CARTA DI IDENTITA", "Codice fiscale", MRZ])
    db.refresh(front)
    assert fake.calls == [] and front.group_id is not None and front.group_id == back.group_id
    assert (front.side, back.side) == ("fronte", "retro") and "fronte" in (front.archive_name or "")


def test_identity_of_different_types_not_paired(db: Session, setup) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    profile, _ = setup
    first = _analyzed(db, profile, "pat.pdf", ["PATENTE DI GUIDA", "Repubblica Italiana", "Bianchi Marco"])
    second = _analyzed(db, profile, "pass.pdf", ["PASSAPORTO", "Repubblica Italiana", "Bianchi Marco"])
    db.refresh(first)
    assert first.group_id is None and second.group_id is None


@pytest.mark.parametrize(("doc_type", "lines"), HEALTH_CASES)
def test_every_health_type_is_analyzed_keeping_its_type(db: Session, setup, doc_type: str, lines: list[str]) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """Ogni tipo sanitario riconosciuto sul PC va all'Analista e tiene il tipo trovato sul PC (non quello dell'AI)."""
    profile, fake = setup
    doc = _analyzed(db, profile, "salute.pdf", lines)
    assert len(fake.calls) == 1
    assert (doc.category, doc.doc_type) == ("salute", doc_type)
