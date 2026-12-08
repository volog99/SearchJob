"""Registro delle modifiche (F51): cosa è cambiato, chi, quando; Annulla per voce; esportazione e importazione."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from searchjob.settings.models import AppSettings, SettingChange
from searchjob.settings.sections import INTERNAL_FIELDS, SECTION_FIELDS
from searchjob.settings.service import (
    MERGED,
    ensure_settings,
    get_settings,
    update_settings,
)

SECTION_OF = {name: section for section, names in SECTION_FIELDS.items() for name in names}
SYSTEM = "SearchJob"
ADMIN = "Amministratore"
LOG_DAYS = 30  # il registro mostra le modifiche degli ultimi 30 giorni (la dicitura nell'interfaccia lo dice)


def record(session: Session, before: dict[str, Any], after: AppSettings, keys: list[str], who: str,
           reason: str | None = None) -> None:
    """Una riga per ogni voce davvero cambiata; per i dizionari una riga per criterio toccato."""
    for key in keys:
        section = SECTION_OF.get(key)
        if section is None:
            continue
        old, new = before.get(key), getattr(after, key)
        if key in MERGED and isinstance(new, dict):
            for sub in sorted(set(new) | set(old or {})):
                if (old or {}).get(sub) != new.get(sub):
                    session.add(SettingChange(section=section, key=key, sub=sub, before=(old or {}).get(sub),
                                              after=new.get(sub), who=who or ADMIN, reason=reason))
        elif old != new:
            session.add(SettingChange(section=section, key=key, before=old, after=new, who=who or ADMIN, reason=reason))
    session.commit()


def _current(settings: AppSettings, row: SettingChange) -> Any:
    value = getattr(settings, row.key)
    return value.get(row.sub) if row.sub is not None and isinstance(value, dict) else value


def status_of(settings: AppSettings, row: SettingChange) -> str:
    if row.undone:
        return "annullata"
    return "annullabile" if _current(settings, row) == row.after else "bloccata"


def list_changes(session: Session, section: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    since = datetime.now(UTC) - timedelta(days=LOG_DAYS)
    query = select(SettingChange).where(SettingChange.at >= since).order_by(col(SettingChange.at).desc()).limit(limit)
    if section:
        query = query.where(SettingChange.section == section)
    settings = get_settings(session)
    return [{"id": str(r.id), "at": r.at.isoformat(), "section": r.section, "key": r.key, "sub": r.sub,
             "before": r.before, "after": r.after, "who": ADMIN if "@" in r.who else r.who, "status": status_of(settings, r),
             "reason": r.reason}
            for r in session.exec(query)]


def undo(session: Session, change_id: uuid.UUID) -> str | None:
    """None se annullata; altrimenti il motivo per cui non si può (testo per l'utente)."""
    row = session.get(SettingChange, change_id)
    if row is None:
        return "Questa modifica non c'è più."
    if row.undone:
        return "Questa modifica è già stata annullata."
    if status_of(get_settings(session), row) == "bloccata":
        return "Il valore è cambiato di nuovo dopo questa modifica: annulla prima quella più recente."
    if row.sub is not None and row.before is None:
        current = ensure_settings(session)
        setattr(current, row.key, {k: v for k, v in getattr(current, row.key).items() if k != row.sub})
        session.add(current)
        session.commit()
    else:
        value: Any = {row.sub: row.before} if row.sub is not None else row.before
        update_settings(session, {row.key: value}, who="", log=False)
    row = session.get(SettingChange, change_id) or row
    row.undone = True
    session.add(row)
    session.commit()
    return None


def export_values(session: Session) -> dict[str, Any]:
    """Tutte le impostazioni visibili: nessuna chiave, nessun dato personale (non stanno in AppSettings)."""
    current = get_settings(session)
    return {name: getattr(current, name) for name in sorted(SECTION_OF)}


Check = Callable[[str, Any], tuple[str | None, Any]]


def import_values(session: Session, values: dict[str, Any], apply: bool, who: str, check_value: Check) -> dict[str, Any]:
    """Anteprima voce per voce (apply=False) o applicazione dei soli cambi validi; il resto si salta con il motivo.
    `check_value` dà (motivo del rifiuto, valore normalizzato) con gli stessi controlli del salvataggio."""
    current = get_settings(session)
    changes: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for key, value in values.items():
        if key in INTERNAL_FIELDS or key not in SECTION_OF:
            skipped.append({"key": key, "reason": "voce sconosciuta"})
            continue
        reason, value = check_value(key, value)
        if reason is not None:
            skipped.append({"key": key, "reason": reason})
        elif getattr(current, key) != value and not (key in MERGED and _contained(getattr(current, key), value)):
            changes.append({"key": key, "section": SECTION_OF[key], "before": getattr(current, key), "after": value})
    if apply and changes:
        update_settings(session, {c["key"]: c["after"] for c in changes}, who=who)
    return {"changes": changes, "skipped": skipped, "applied": len(changes) if apply else 0}


def _contained(old: dict[str, Any], new: Any) -> bool:
    return isinstance(new, dict) and all(old.get(k) == v for k, v in new.items())
