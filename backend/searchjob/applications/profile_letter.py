"""Lettera di presentazione nel profilo (spec Fase 9 §5).

La lettera generale si riscrive da sola quando entrano dati nuovi, entro il tetto mensile di spesa AI
automatica e mai sopra una lettera modificata a mano. «Adatta a un annuncio» ne salva una a parte.
"""

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func
from sqlmodel import Field, Session, SQLModel, col, select

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.models import AiCall
from searchjob.ai.runner import AllModelsFailed, automatic, run_role
from searchjob.core import tasks
from searchjob.core.errors import friendly
from searchjob.cv import FidelityError, check_fidelity
from searchjob.cv.refresh import sheet_hash
from searchjob.profiles import Preferences, Sheet
from searchjob.profiles.models import Profile

DEFAULT_ESTIMATE_EUR = 0.01
REFRESH_DELAY = 10.0
_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")  # segnaposto della pseudonimizzazione rimasti nel testo


def _now() -> datetime:
    return datetime.now(UTC)


class ProfileLetter(SQLModel, table=True):
    __tablename__ = "profile_letter"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    kind: str = Field(default="generale", max_length=10)  # generale | annuncio
    job_id: uuid.UUID | None = Field(default=None, foreign_key="job.id", ondelete="CASCADE")
    text: str = ""
    edited: bool = False  # modificata a mano: l'aggiornamento automatico non la tocca più
    sheet_hash: str | None = Field(default=None, max_length=64)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


def _sheet(profile: Profile) -> Sheet:
    return Sheet.model_validate(profile.sheet or {})


def has_data(sheet: Sheet) -> bool:
    return any([sheet.work, sheet.education, sheet.skills, sheet.languages, sheet.patenti, sheet.attestati,
                sheet.certificates])


def general(session: Session, profile_id: uuid.UUID) -> ProfileLetter | None:
    return session.exec(select(ProfileLetter).where(ProfileLetter.profile_id == profile_id,
                                                    ProfileLetter.kind == "generale")).first()


def auto_spent(session: Session, now: datetime | None = None) -> float:
    """Spesa AI automatica del mese in corso (tutti i profili: il tetto è dell'app)."""
    now = now or _now()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = session.exec(select(func.sum(AiCall.cost_eur)).where(col(AiCall.auto).is_(True),
                                                                  AiCall.created_at >= start)).one()
    return float(total or 0.0)


def estimate_eur(session: Session) -> float:
    """Costo stimato di una lettera: media delle ultime lettere scritte, altrimenti un centesimo."""
    costs = session.exec(select(AiCall.cost_eur).where(AiCall.role == "copywriter", col(AiCall.ok).is_(True))
                         .order_by(col(AiCall.created_at).desc()).limit(5)).all()
    return round(sum(costs) / len(costs), 4) if costs else DEFAULT_ESTIMATE_EUR


def _cap(session: Session) -> float:
    from searchjob.settings.service import get_settings

    return float(get_settings(session).auto_ai_monthly_cap_eur or 0.0)


def cap_reached(session: Session) -> bool:
    return auto_spent(session) + estimate_eur(session) > _cap(session)


def letter_status(session: Session, profile: Profile) -> dict[str, Any]:
    letter = general(session, profile.id)
    adapted = session.exec(select(ProfileLetter).where(ProfileLetter.profile_id == profile.id,
                                                       ProfileLetter.kind == "annuncio")
                           .order_by(col(ProfileLetter.created_at).desc())).all()
    current = sheet_hash(_sheet(profile))
    return {"letter": letter, "adapted": list(adapted), "has_data": has_data(_sheet(profile)),
            "outdated": bool(letter and letter.sheet_hash != current), "cap_reached": cap_reached(session),
            "estimate_eur": estimate_eur(session)}


def _write(session: Session, profile: Profile, skill: str, payload: dict[str, Any],
           subscription_level: str | None = None) -> str:
    sheet = _sheet(profile)
    result = run_role("copywriter", {"profilo": sheet.model_dump(mode="json", exclude_none=True), **payload},
                      profile_id=profile.id, session=session, skills=[skill], subscription_level=subscription_level)
    paragraphs = [p for p in (_LEFTOVER.sub("", p).strip() for p in result.get("paragraphs", [])) if p]
    text = "\n\n".join(paragraphs)
    violations = check_fidelity(sheet, text)
    if violations:
        agent_errors.record(session, "copywriter", "bozza_non_fedele",
                            "Lettera del profilo: " + agent_errors.describe(violations), profile_id=profile.id)
        raise FidelityError(violations)
    name = sheet.basics.name
    return f"{text}\n\nCordiali saluti\n{name}" if name else text


def write_general(session: Session, profile: Profile, subscription_level: str | None = None) -> ProfileLetter:
    prefs = Preferences.model_validate(profile.preferences or {})
    text = _write(session, profile, "generica", {"ruoli_desiderati": prefs.roles_wanted}, subscription_level)
    letter = general(session, profile.id) or ProfileLetter(profile_id=profile.id)
    letter.text, letter.edited, letter.updated_at = text, False, _now()
    letter.sheet_hash = sheet_hash(_sheet(profile))
    session.add(letter)
    session.commit()
    session.refresh(letter)
    return letter


def save_text(session: Session, profile: Profile, text: str) -> ProfileLetter:
    letter = general(session, profile.id) or ProfileLetter(profile_id=profile.id, sheet_hash=sheet_hash(_sheet(profile)))
    letter.text, letter.edited, letter.updated_at = text, True, _now()
    session.add(letter)
    session.commit()
    session.refresh(letter)
    return letter


def adapt(session: Session, profile: Profile, job: Any) -> ProfileLetter:
    base = general(session, profile.id)
    text = _write(session, profile, "riadatta", {"lettera_base": base.text if base else "",
                                                 "annuncio": {k: v for k, v in (job.data or {}).items()
                                                              if k in ("title", "company", "description", "comune")}})
    letter = session.exec(select(ProfileLetter).where(ProfileLetter.profile_id == profile.id,
                                                      ProfileLetter.job_id == job.id)).first()
    letter = letter or ProfileLetter(profile_id=profile.id, kind="annuncio", job_id=job.id)
    letter.text, letter.updated_at, letter.sheet_hash = text, _now(), sheet_hash(_sheet(profile))
    session.add(letter)
    session.commit()
    session.refresh(letter)
    return letter


def schedule(profile_id: Any) -> None:
    """Da chiamare dopo il commit dei dati nuovi (regola 149)."""
    if tasks.is_registered("letter.refresh"):
        tasks.submit_debounced("letter.refresh", {"profile_id": str(profile_id)}, delay=REFRESH_DELAY)


def run_refresh(payload: dict[str, Any]) -> dict[str, Any]:
    from searchjob.core.db import engine

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"skipped": "profilo eliminato"}
        if not has_data(_sheet(profile)):
            return {"skipped": "profilo senza dati"}
        letter = general(session, profile.id)
        if letter is not None and letter.sheet_hash == sheet_hash(_sheet(profile)):
            return {"skipped": "già aggiornata"}
        if letter is not None and letter.edited:
            return {"skipped": "modificata a mano"}
        if cap_reached(session):
            return {"skipped": "tetto di spesa automatica raggiunto"}
        tasks.report(30, "Scrivo la lettera di presentazione con i dati nuovi del profilo")
        try:
            with automatic():
                write_general(session, profile, subscription_level="bilanciato")  # con l'abbonamento: sonnet
        except (AllModelsFailed, FidelityError) as exc:
            return {"skipped": f"lettera non scritta: {friendly(exc)}"}
        return {"lettera": "generata"}


tasks.register("letter.refresh", run_refresh)
