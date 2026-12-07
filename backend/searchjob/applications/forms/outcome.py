"""Esito di un invio (spec 2026-12-07 §4.6): mai dal solo clic.

Contratto (tappa C0): la logica a tre segnali arriva in I8; fino ad allora ogni esito è «incerto», che blocca
ogni nuovo invio automatico della candidatura e chiede al capo."""

from dataclasses import dataclass
from typing import Literal

Verdict = Literal["confermata", "in_attesa", "incerto"]


@dataclass(frozen=True)
class Evidence:
    page: bool  # testo di conferma o URL «thank|success|grazie|confirm»
    request: bool  # POST/PUT d'invio allo stesso dominio, 2xx/3xx, senza `errors`
    email: bool | None  # conferma dell'azienda entro 30 minuti; None = non ancora guardata


def verdict(e: Evidence) -> Verdict:  # noqa: ARG001 - firma del contratto C0
    return "incerto"
