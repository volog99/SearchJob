"""Proposte automatiche (spec Fase 9 §2): i dati senza conflitto entrano da soli e si possono annullare.

Restano «da confermare» i conflitti e i dati personali sensibili (nome, data di nascita);
un dato identico a uno già presente diventa «doppione» e non si ripete.
"""

from typing import Any

from sqlmodel import Session

from searchjob.core import tasks
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import _LISTS, Patch, Sheet, apply_patch, conflicts

SENSITIVE = frozenset({"name", "birthDate"})
CHECKS_DELAY = 5.0


def enabled(session: Session) -> bool:
    from searchjob.settings.service import get_settings

    return bool(get_settings(session).auto_accept_proposals)


def _same(a: Any, b: Any) -> bool:
    return str(a).strip().lower() == str(b).strip().lower()


def _is_duplicate(sheet: Sheet, patch: Patch) -> bool:
    if patch.op != "add" or patch.path not in _LISTS:
        return False
    wanted = {k: v for k, v in patch.value.items() if v not in (None, "", [])}
    return any(all(_same(item.get(k), v) for k, v in wanted.items())
               for item in (i.model_dump(mode="json", exclude={"source"}) for i in getattr(sheet, patch.path)))


def _sensitive(patch: Patch) -> bool:
    return patch.op == "update" and patch.path == "basics" and any(patch.value.get(k) for k in SENSITIVE)


def _before(data: dict[str, Any], patch: Patch) -> dict[str, Any] | None:
    """Com'era il punto della scheda che un aggiornamento cambia: serve ad «Annulla»."""
    if patch.op != "update":
        return None
    if "/" in patch.path:
        name, index = patch.path.split("/", 1)
        return {"value": data[name][int(index)]}
    return {"value": data.get(patch.path)}


def apply_safe(session: Session, profile: Profile, proposals: list[Any]) -> tuple[int, int]:
    """Applica le proposte sicure appena create; restituisce (aggiunti, da confermare)."""
    if not proposals or not enabled(session):
        return 0, len(proposals)
    sheet, added, pending = Sheet.model_validate(profile.sheet or {}), 0, 0
    for proposal in proposals:
        patch = Patch.model_validate(proposal.patch)
        if _is_duplicate(sheet, patch):
            proposal.status = "doppione"
        elif _sensitive(patch) or conflicts(sheet, patch):
            pending += 1
        else:
            proposal.previous = _before(sheet.model_dump(mode="json"), patch)
            sheet = apply_patch(sheet, patch)
            proposal.status = "automatica"
            added += 1
        session.add(proposal)
    if added:
        profile.sheet = sheet.model_dump(mode="json", exclude_none=True)
        session.add(profile)
    return added, pending


def schedule_checks(profile_id: Any) -> None:
    """Controllo del profilo dopo i dati entrati da soli: da chiamare dopo il commit (regola 148)."""
    if tasks.is_registered("profile.checks"):
        tasks.submit_debounced("profile.checks", {"profile_id": str(profile_id)}, delay=CHECKS_DELAY)
    from searchjob.applications import profile_letter
    from searchjob.cv import refresh

    refresh.schedule(profile_id)
    profile_letter.schedule(profile_id)


def _restore(current: Any, before: Any, patch: Patch) -> Any:
    """Rimette com'erano solo le chiavi che la proposta ha cambiato: le correzioni fatte dopo restano."""
    if not isinstance(current, dict) or not isinstance(before, dict):
        return before
    out = dict(current)
    for key in patch.value:
        if key == "location" and isinstance(patch.value[key], dict):
            old = before.get("location") or {}
            out["location"] = {**(current.get("location") or {}),
                               **{k: old.get(k) for k in patch.value["location"]}}
        else:
            out[key] = before.get(key)
    return out


def undo(session: Session, proposal: Any) -> Profile:
    """Toglie dalla scheda un dato entrato da solo (o rimette com'era un aggiornamento)."""
    profile = session.get(Profile, proposal.profile_id)
    assert profile is not None
    patch = Patch.model_validate(proposal.patch)
    data = Sheet.model_validate(profile.sheet or {}).model_dump(mode="json")
    if patch.op == "add":
        items = data.get(patch.path) or []
        for i in range(len(items) - 1, -1, -1):
            item = items[i]
            if (str((item.get("source") or {}).get("document_id")) == str(patch.source.document_id)
                    and all(_same(item.get(k), v) for k, v in patch.value.items() if v not in (None, "", []))):
                del items[i]
                break
    elif proposal.previous is not None:
        before = proposal.previous.get("value")
        if "/" in patch.path:
            name, index = patch.path.split("/", 1)
            data[name][int(index)] = _restore(data[name][int(index)], before, patch)
        else:
            data[patch.path] = _restore(data.get(patch.path), before, patch)
    profile.sheet = Sheet.model_validate(data).model_dump(mode="json", exclude_none=True)
    proposal.status = "annullata"
    session.add_all([profile, proposal])
    session.commit()
    session.refresh(profile)
    schedule_checks(profile.id)
    return profile
