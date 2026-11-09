"""Riserva quando il modello scelto per un ruolo non è disponibile (spec Selezione rapida §7.4)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select

from searchjob.ai import roles
from searchjob.ai.models import RoleSetting

Fallback = Literal["consigliato", "solo_locali", "fermati"]
DEFAULT: Fallback = "consigliato"


def fallback_of(setting: RoleSetting | None) -> str:
    return (setting.fallback if setting else None) or DEFAULT


def restrict[T](chain: list[T], fallback: str, is_local: Callable[[T], bool], *, chosen_missing: bool = False) -> list[T]:
    """Il primo della catena è il modello scelto; la riserva dipende dalla scelta del ruolo.

    `chosen_missing`: il ruolo ha un modello fisso ma la sua chiave non c'è più. Allora la catena è tutta riserva:
    con «solo locali» non deve passare nessun modello cloud (privacy), con «fermati» non parte niente.
    """
    head = [] if chosen_missing else chain[:1]
    rest = chain if chosen_missing else chain[1:]
    if fallback == "fermati":
        return head
    if fallback == "solo_locali":
        return head + [x for x in rest if is_local(x)]
    return chain


def stop_reasons[T](fallback: str, chain: list[T], is_local: Callable[[T], bool], *,
                    chosen_missing: bool = False) -> list[str]:
    """Perché la riserva non ha potuto aiutare: si aggiunge ai motivi dell'errore."""
    if fallback == "fermati":
        return ["Riserva disattivata per questo ruolo («Fermati e avvisami»): il compito si ferma"]
    if fallback == "solo_locali" and not any(is_local(x) for x in (chain if chosen_missing else chain[1:])):
        return ["Nessun modello locale per la riserva (Ollama o LM Studio): il compito si ferma"]
    return []


def mark(session: Session, role: str, model: str, index: int, reasons: list[str]) -> None:
    """Dopo una risposta riuscita: segna o toglie la riserva del ruolo (la data resta quella del primo giorno)."""
    row = session.get(RoleSetting, role)
    if index == 0:
        if row and (row.reserve_model or row.reserve_since):
            clear(row)
            session.add(row)
            session.commit()
        return
    row = row or RoleSetting(role=role)
    row.reserve_model = model
    row.reserve_reason = (reasons[0] if reasons else "modello scelto non disponibile")[:300]
    row.reserve_since = row.reserve_since or datetime.now(UTC)
    session.add(row)
    session.commit()


def clear(row: RoleSetting) -> None:
    row.reserve_model = row.reserve_reason = row.reserve_since = None


def clear_for_connection(session: Session, conn_id: uuid.UUID) -> None:
    """Chiave verificata di nuovo con successo: i ruoli che la usano tornano al modello scelto."""
    rows = session.exec(select(RoleSetting).where(RoleSetting.connection_id == conn_id)).all()
    for row in rows:
        if row.reserve_model or row.reserve_since:
            clear(row)
            session.add(row)
    session.commit()


def _label(role: str) -> str:
    try:
        return roles.load_role(role).label
    except (OSError, KeyError, ValueError):  # ruolo tolto (es. plugin disinstallato): nome leggibile
        return role.replace("_", " ").capitalize()


def notes(session: Session) -> list[str]:
    """Ruoli in riserva per «Da fare oggi»: una voce per ruolo, non una per chiamata."""
    out = []
    for row in session.exec(select(RoleSetting).where(col(RoleSetting.reserve_model).is_not(None))).all():
        text = f"«{_label(row.role)}» in riserva: usa {row.reserve_model}"
        if row.reserve_reason:
            text += f" perché {row.reserve_reason}"
        if row.reserve_since:
            since = row.reserve_since if row.reserve_since.tzinfo else row.reserve_since.replace(tzinfo=UTC)
            day = since.astimezone(ZoneInfo("Europe/Rome"))
            text += f" (dal {day.day}/{day.month})"
        out.append(text)
    return out
