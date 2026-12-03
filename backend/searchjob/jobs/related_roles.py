"""Ruoli vicini (spec connettori e carriera §2.5): mestieri ESCO con competenze essenziali in comune, in locale.

Nessuna rete e nessuna AI: si leggono i file ESCO in `data/esco/` (`scripts/esco_download.py`). Affinità = competenze
essenziali del ruolo vicino già possedute (essenziali e facoltative del mestiere dell'utente, più le competenze
della scheda) diviso l'unione delle competenze essenziali dei due mestieri."""

from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel

from searchjob.jobs import esco
from searchjob.jobs.learning import Course, known_courses
from searchjob.jobs.occupation import occupation
from searchjob.profiles import Preferences, Sheet

MAX_ROLES, MAX_SKILLS, MAX_COURSES, MAX_CANDIDATES = 8, 8, 3, 6
MIN_SHARED = 2  # sotto le 2 competenze in comune un mestiere non è «vicino»
INSTALL = "python3 scripts/esco_download.py <zip ESCO in italiano>"
NO_ESCO = ("Per i ruoli vicini serve la classificazione europea ESCO in italiano, che resta sul PC: scarica lo zip "
           f"CSV da esco.ec.europa.eu e installalo con «{INSTALL}» (guida di avvio, sezione ESCO).")
NO_RELATIONS = ("I file ESCO installati non hanno le competenze delle professioni: reinstalla lo zip con "
                f"«{INSTALL}».")
NO_ROLE = ("Scrivi la professione che cerchi nelle Preferenze (mansioni) o il tuo titolo nel profilo: i ruoli vicini "
           "partono da lì.")

Status = Literal["ok", "no_esco", "no_relations", "no_role", "unknown_role"]


class RelatedRole(BaseModel):
    label: str
    uri: str
    isco: str = ""
    affinity: int  # 0-100
    shared: list[str] = []
    missing: list[str] = []
    courses: list[Course] = []  # corsi già noti a SearchJob per le competenze mancanti


class RelatedRoles(BaseModel):
    status: Status
    message: str = ""
    role: str | None = None  # mansione da cui si parte
    occupation: str | None = None  # professione ESCO riconosciuta
    candidates: list[str] = []  # mansioni del profilo fra cui scegliere
    items: list[RelatedRole] = []


def candidate_roles(profile: Any) -> list[str]:
    """Mansioni cercate, poi titolo e posizioni della scheda, senza doppioni né voci vuote."""
    prefs = Preferences.model_validate(profile.preferences or {})
    sheet = Sheet.model_validate(profile.sheet or {})
    out: dict[str, str] = {}
    for name in [*prefs.roles_wanted, sheet.basics.label, *(w.position for w in sheet.work)]:
        text = (name or "").strip()
        if text:
            out.setdefault(esco._key(text), text)
    return list(out.values())[:MAX_CANDIDATES]


def _sheet_skills(profile: Any, relations: esco.EscoRelations) -> set[str]:
    sheet = Sheet.model_validate(profile.sheet or {})
    return {uri for s in sheet.skills if s.name and (uri := relations.skill_uris.get(esco._key(s.name)))}


def _labels(uris: set[str], relations: esco.EscoRelations) -> list[str]:
    return sorted((relations.skill_labels[u] for u in uris), key=str.lower)[:MAX_SKILLS]


def _courses(missing: list[str], zone: str | None) -> list[Course]:
    found = {c.name: c for skill in missing for c in known_courses(skill, zone)}
    return list(found.values())[:MAX_COURSES]


def related_roles(profile: Any, role: str | None = None) -> RelatedRoles:
    candidates = candidate_roles(profile)
    index, relations = esco.load_index(), esco.load_relations()
    if index is None:
        return RelatedRoles(status="no_esco", message=NO_ESCO, candidates=candidates)
    if relations is None:
        return RelatedRoles(status="no_relations", message=NO_RELATIONS, candidates=candidates)
    wanted = [role.strip()] if role and role.strip() else candidates
    if not wanted:
        return RelatedRoles(status="no_role", message=NO_ROLE)
    start, uri, label = wanted[0], None, ""
    for name in wanted:  # la prima mansione che ESCO riconosce
        uri, label = occupation(name)
        if uri:
            start = name
            break
    if uri is None:
        start = wanted[0]
        return RelatedRoles(status="unknown_role", role=start, candidates=candidates,
                            message=f"«{start}» non è tra le professioni ESCO: scrivi nelle Preferenze un nome più "
                                    "comune (es. «magazziniere», «cuoco»).")
    base = relations.essential.get(uri, frozenset())
    owned = base | relations.optional.get(uri, frozenset()) | _sheet_skills(profile, relations)
    zone = Preferences.model_validate(profile.preferences or {}).zone
    names = {o.uri: o for o in index.entries}
    counts = Counter(occ for skill in owned for occ in relations.by_skill.get(skill, ()))
    items: list[RelatedRole] = []
    for occ, shared in counts.items():
        if occ == uri or shared < MIN_SHARED or occ not in names:
            continue
        need = relations.essential[occ]
        missing = _labels(set(need - owned), relations)
        items.append(RelatedRole(label=names[occ].labels[0], uri=occ, isco=names[occ].isco,
                                 affinity=round(100 * shared / len(need | base)),
                                 shared=_labels(set(need & owned), relations), missing=missing,
                                 courses=_courses(missing, zone)))
    items.sort(key=lambda r: (-r.affinity, -len(r.shared), r.label.lower()))
    message = "" if items else f"Nessun ruolo vicino con almeno {MIN_SHARED} competenze in comune con «{label}»."
    return RelatedRoles(status="ok", message=message, role=start, occupation=label, candidates=candidates,
                        items=items[:MAX_ROLES])
