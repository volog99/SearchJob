"""Aziende preferite del capo: per loro l'invio automatico si prepara ma aspetta la sua conferma
(`gate.GateVerdict.needs_confirmation`).

Contratto (tappa C0): finché la funzione non c'è, nessuna azienda è preferita (ritorno prudente: nessuna
conferma chiesta in più, e `gate.pre` resta l'unico che decide)."""

from typing import Any

from sqlmodel import Session

from searchjob.companies.models import Company


def preferred(session: Session, profile: Any, company: Company) -> bool:  # noqa: ARG001 - firma del contratto C0
    return False
