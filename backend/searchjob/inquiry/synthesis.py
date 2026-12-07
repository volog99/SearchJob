"""Sintesi con il ruolo `reputazione_soggetto` (spec §4.4, §6). Tappa N3."""

import uuid

from sqlmodel import Session

from searchjob.inquiry.types import Evidence, Report, Subject


def synthesize(session: Session, subjects: list[Subject], evidence: list[Evidence], signals: list[Evidence], *,
               profile_id: uuid.UUID) -> Report:
    """Prove numerate (max 60) + segnali locali → `run_role(data=Data.PUBLIC_TEXT)`; il nome della persona diventa
    `<PERSONA_1>` prima dell'invio e torna in locale nell'uscita; poi la verifica locale (`fidelity.check`)."""
    raise NotImplementedError
