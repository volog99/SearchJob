"""Aziende preferite del capo (spec dell'invio §6.6): per loro SearchJob prepara tutto, ma l'invio aspetta la sua
conferma anche in «Da solo» (`gate.GateVerdict.needs_confirmation`, codice `azienda_preferita`).

Contratto (tappa C0): l'elenco e il riconoscimento del nome (come `excluded`) arrivano in I1c. Oggi l'elenco non
esiste, quindi nessuna azienda è preferita e il ritorno è False. Questo False non fa partire nulla da solo: il pezzo
«preferite» è in `gate.REQUIRED_PIECES` e, finché I11 non lo registra, `gate.auto_send_enabled` resta spento."""

from typing import Any

from sqlmodel import Session

from searchjob.companies.models import Company


def preferred(session: Session, profile: Any, company: Company) -> bool:  # noqa: ARG001 - firma del contratto C0
    return False
