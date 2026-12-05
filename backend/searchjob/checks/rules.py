"""Controlli sulla scheda: deterministici (date, buchi, scadenze) più il Revisore AI per il resto."""

import calendar
import uuid
from datetime import date
from typing import Any

from sqlmodel import Session, select

from searchjob.checks.models import Finding
from searchjob.core import clock, tasks
from searchjob.documents import sensitivity
from searchjob.documents.models import JOB_FILE, SENSITIVE, Document
from searchjob.profiles import Sheet, normalize_name
from searchjob.profiles.dates import PartialDate, months_between, parse_it_date
from searchjob.profiles.models import Profile

MIN_GAP_MONTHS = 3
WARN_DAYS = 60


def _fmt(d: PartialDate) -> str:
    return f"{d.month:02d}/{d.year}" if d.month else str(d.year)


def career_gaps(sheet: Sheet, min_months: int = MIN_GAP_MONTHS) -> list[Finding]:
    periods = []
    for w in sheet.work:
        start, end = parse_it_date(w.startDate), parse_it_date(w.endDate) if w.endDate else PartialDate(ongoing=True)
        if start and start.year:
            periods.append((start, end))
    periods.sort(key=lambda p: (p[0].year, p[0].month or 1))
    found, reach = [], None
    for start, end in periods:
        if reach is not None and not reach.ongoing:
            gap = months_between(reach, start) - 1
            if gap > min_months:
                found.append(Finding(kind="buco", fingerprint=f"buco:{_fmt(reach)}-{_fmt(start)}",
                                     message=f"Periodo senza attività tra {_fmt(reach)} e {_fmt(start)} ({gap} mesi). "
                                             "Puoi indicare corsi, formazione o altre attività svolte.",
                                     profile_id=uuid.UUID(int=0)))
        if end is None or end.ongoing:
            reach = PartialDate(ongoing=True)
        elif reach is None or reach.ongoing is False and (end.year, end.month or 12) > (reach.year, reach.month or 12):
            reach = end
    return found


def date_mismatches(sheet: Sheet, others: list[tuple[str, dict[str, Any]]]) -> list[Finding]:
    found = []
    for i, w in enumerate(sheet.work):
        for source, item in others:
            if normalize_name(item.get("name")) != normalize_name(w.name) or not w.name:
                continue
            for key, label in (("startDate", "inizia"), ("endDate", "termina")):
                mine, theirs = getattr(w, key), item.get(key)
                if mine and theirs and mine != theirs:
                    found.append(Finding(
                        kind="incongruenza", fingerprint=f"date:{normalize_name(w.name)}:{key}:{mine}:{theirs}",
                        message=f"{w.name}: nella scheda {label} {mine}, nel documento «{source}» {theirs}.",
                        action={"op": "update", "path": f"work/{i}", "value": {key: theirs}},
                        profile_id=uuid.UUID(int=0)))
    return found


def _to_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        parsed = parse_it_date(value)
        if parsed is None or parsed.year is None:
            return None
        month = parsed.month or 12
        return date(parsed.year, month, calendar.monthrange(parsed.year, month)[1])


def expiries(sheet: Sheet, today: date, warn_days: int = WARN_DAYS) -> list[Finding]:
    items = [(f"Attestato «{a.nome}»", a.scadenza) for a in sheet.attestati]
    items += [(f"Patente {'/'.join(p.categorie)}{' con CQC' if p.cqc else ''}", p.scadenza) for p in sheet.patenti]
    found = []
    for label, raw in items:
        expiry = _to_date(raw)
        if expiry is None:
            continue
        days = (expiry - today).days
        if days <= warn_days:
            state = "è scaduto/a" if days < 0 else f"scade il {expiry:%d/%m/%Y}"
            found.append(Finding(kind="scadenza", fingerprint=f"scad:{label}:{expiry}", message=f"{label} {state}.",
                                 profile_id=uuid.UUID(int=0)))
    return found


def _other_sources(session: Session, profile_id: uuid.UUID) -> list[tuple[str, dict[str, Any]]]:
    docs = session.exec(select(Document).where(Document.profile_id == profile_id, Document.extracted != None)).all()  # noqa: E711
    out = []
    for d in docs:
        for patch in (d.extracted or {}).get("patches", []):
            if patch.get("path") == "work":
                out.append((d.doc_type or d.original_name, patch.get("value", {})))
    return out


def _ai_findings(session: Session, profile: Profile, sheet: Sheet) -> list[Finding]:
    from searchjob.ai.runner import AllModelsFailed, checks_level, run_role

    if not (sheet.work or sheet.education or sheet.skills):
        return []
    # ruolo automatico: solo documenti analizzati, mai d'identità né nel dubbio (riconosciuti sul PC: una categoria
    # vuota non basta a dire «non è identità»); la Salute sì (spec Provider AI liberi §3, §5.2)
    docs = session.exec(select(Document).where(Document.profile_id == profile.id,
                                               Document.status == "analizzato")).all()
    texts = [d.text[:6000] for d in docs if d.text and d.category not in SENSITIVE
             and d.category != JOB_FILE  # l'allegato di un annuncio non parla dell'utente
             and sensitivity(d) is None]
    try:
        result = run_role("revisore", {"scheda": sheet.model_dump(mode="json", exclude_none=True),
                                       "documenti": texts[:5]}, profile_id=profile.id, session=session,
                          level=checks_level(session))  # di forma: economico, salvo «qualita» in automatico
    except AllModelsFailed:
        return []
    return [Finding(kind=f["kind"], message=f["message"], fingerprint=f"ai:{f['kind']}:{f['message'][:120]}",
                    profile_id=profile.id) for f in result.get("findings", [])]


def run_checks(session: Session, profile: Profile, *, use_ai: bool = True, today: date | None = None) -> list[Finding]:
    sheet = Sheet.model_validate(profile.sheet or {})
    found = (career_gaps(sheet) + date_mismatches(sheet, _other_sources(session, profile.id))
             + expiries(sheet, today or clock.today_rome()))
    if use_ai:
        found += _ai_findings(session, profile, sheet)
    existing = set(session.exec(select(Finding.fingerprint).where(Finding.profile_id == profile.id)).all())
    new = []
    for f in found:
        if f.fingerprint not in existing:
            f.profile_id = profile.id
            existing.add(f.fingerprint)
            session.add(f)
            new.append(f)
    session.commit()
    return new


def run_checks_task(payload: dict) -> dict:
    from searchjob.ai.runner import automatic
    from searchjob.applications import auto_cap_reached
    from searchjob.core.db import engine

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"skipped": True}
        tasks.report(10, "Controllo scadenze e dati mancanti del profilo")
        with automatic():  # lavoro in background: conta nella spesa AI automatica
            # tetto di spesa automatica raggiunto: restano i controlli senza AI
            return {"new": len(run_checks(session, profile, use_ai=not auto_cap_reached(session)))}


tasks.register("profile.checks", run_checks_task)
