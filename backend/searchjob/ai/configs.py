"""Configurazioni con nome dei ruoli (spec Selezione rapida §7.3): una sola attiva, «Consigliata» sempre presente."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob.ai import first_choice, reserve
from searchjob.ai.models import AiSettings, ProviderConnection, RoleConfig, RoleSetting

BUILTIN_NAME = "Consigliata"
DEFAULT_LEVEL = "bilanciato"
LEVELS = {"economico", "bilanciato", "qualita"}
FALLBACKS = {"consigliato", "solo_locali", "fermati"}


def choice_of(row: RoleSetting) -> dict[str, Any]:
    return {"mode": row.mode, "connection_id": str(row.connection_id) if row.connection_id else None,
            "model": row.model, "fallback": reserve.fallback_of(row)}


def _is_default(choice: dict[str, Any]) -> bool:
    return choice.get("mode", "auto") != "fisso" and choice.get("fallback", reserve.DEFAULT) == reserve.DEFAULT


def _normalized(choices: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for role, c in (choices or {}).items():
        c = {"mode": c.get("mode") or "auto", "connection_id": c.get("connection_id"), "model": c.get("model"),
             "fallback": c.get("fallback") or reserve.DEFAULT}
        if c["mode"] != "fisso":
            c["connection_id"] = c["model"] = None
        if not _is_default(c):
            out[role] = c
    return out


def current_level(session: Session) -> str:
    return (session.get(AiSettings, 1) or AiSettings()).level


def current_choices(session: Session) -> dict[str, Any]:
    return _normalized({r.role: choice_of(r) for r in session.exec(select(RoleSetting)).all()})


def is_modified(session: Session, cfg: RoleConfig) -> bool:
    """Solo la configurazione attiva può risultare «modificata» rispetto alla scelta corrente."""
    return cfg.active and (cfg.level != current_level(session)
                           or _normalized(cfg.choices) != current_choices(session))


def _builtin(session: Session, owner_id: uuid.UUID) -> RoleConfig:
    """«Consigliata» non ancora salvata: id fisso per utente, così quello mostrato vale anche per attivarla."""
    return RoleConfig(id=uuid.uuid5(owner_id, "consigliata"), owner_id=owner_id,
                      name=_unique_name(session, owner_id, BUILTIN_NAME), level=DEFAULT_LEVEL, choices={},
                      builtin=True)


def ensure_builtin(session: Session, owner_id: uuid.UUID) -> None:
    exists = session.exec(select(RoleConfig).where(RoleConfig.owner_id == owner_id,
                                                   col(RoleConfig.builtin).is_(True))).first()
    if exists is None:
        session.add(_builtin(session, owner_id))
        try:
            session.commit()
        except IntegrityError:  # salvata nel frattempo da un'altra richiesta (l'id è fisso)
            session.rollback()


def list_configs(session: Session, owner_id: uuid.UUID) -> list[RoleConfig]:
    """Solo lettura (la chiama una GET): se «Consigliata» non è ancora salvata, la si mostra lo stesso."""
    rows = list(session.exec(select(RoleConfig).where(RoleConfig.owner_id == owner_id)).all())
    if not any(c.builtin for c in rows):
        rows.append(_builtin(session, owner_id))
    return sorted(rows, key=lambda c: (not c.builtin, c.name.lower()))


def _unique_name(session: Session, owner_id: uuid.UUID, wanted: str | None,
                 exclude: uuid.UUID | None = None) -> str:
    taken = {c.name for c in session.exec(select(RoleConfig).where(RoleConfig.owner_id == owner_id)).all()
             if c.id != exclude}
    base = (wanted or "").strip()[:70]
    if not base:  # nessun campo obbligatorio: si propone «Configurazione N»
        n = 1
        while f"Configurazione {n}" in taken:
            n += 1
        return f"Configurazione {n}"
    name, n = base, 2
    while name in taken:
        name, n = f"{base} {n}", n + 1
    return name


def _set_active(session: Session, cfg: RoleConfig) -> None:
    mine = select(RoleConfig).where(RoleConfig.owner_id == cfg.owner_id, col(RoleConfig.active).is_(True))
    for other in session.exec(mine).all():
        other.active = False  # una sola attiva per utente; quelle degli altri non si toccano
        session.add(other)
    cfg.active = True
    session.add(cfg)


def save_current(session: Session, owner_id: uuid.UUID, name: str | None) -> RoleConfig:
    cfg = RoleConfig(owner_id=owner_id, name=_unique_name(session, owner_id, name), level=current_level(session),
                     choices=current_choices(session))
    _set_active(session, cfg)
    session.commit()
    session.refresh(cfg)
    return cfg


def rename(session: Session, cfg: RoleConfig, name: str | None) -> None:
    if name and name.strip() and name.strip() != cfg.name:
        cfg.name = _unique_name(session, cfg.owner_id, name, exclude=cfg.id)


def update_from_current(session: Session, cfg: RoleConfig) -> None:
    cfg.level, cfg.choices = current_level(session), current_choices(session)
    _set_active(session, cfg)


def touch(session: Session, cfg: RoleConfig) -> RoleConfig:
    cfg.updated_at = datetime.now(UTC)
    session.add(cfg)
    session.commit()
    session.refresh(cfg)
    return cfg


def _connection_exists(session: Session, value: str | None) -> bool:
    try:
        return bool(value) and session.get(ProviderConnection, uuid.UUID(str(value))) is not None
    except ValueError:
        return False


def activate(session: Session, cfg: RoleConfig, labels: dict[str, str]) -> list[str]:
    """Applica livello, modelli e riserva di tutti i ruoli; chiave sparita → «Automatico» con un avviso."""
    warnings: list[str] = []
    level_row = session.get(AiSettings, 1) or AiSettings()
    level_row.level = cfg.level if cfg.level in LEVELS else DEFAULT_LEVEL
    session.add(level_row)
    for role, label in labels.items():
        choice = (cfg.choices or {}).get(role) or {}
        row = session.get(RoleSetting, role) or RoleSetting(role=role)
        before = first_choice.choice_of(row)
        fixed = choice.get("mode") == "fisso" and bool(choice.get("model"))
        if fixed and not _connection_exists(session, choice.get("connection_id")):
            warnings.append(f"«{label}»: la chiave scelta non c'è più, il ruolo passa ad «Automatico»")
            fixed = False
        row.mode = "fisso" if fixed else "auto"
        row.connection_id = uuid.UUID(str(choice["connection_id"])) if fixed else None
        row.model = choice.get("model") if fixed else None
        row.fallback = choice.get("fallback") if choice.get("fallback") in FALLBACKS else reserve.DEFAULT
        reserve.clear(row)
        first_choice.forget_if_changed(row, before)  # modello cambiato: la scelta iniziale si riapre
        session.add(row)
    _set_active(session, cfg)
    session.commit()
    session.refresh(cfg)
    return warnings
