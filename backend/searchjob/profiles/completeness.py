"""Cosa manca a profilo e preferenze per una ricerca o un CV. Solo un avviso: nessun campo è obbligatorio.
Legge i dati grezzi in modo tollerante (None, stringhe vuote, voci vuote) senza mai fallire."""

from typing import Any, Literal

from pydantic import BaseModel

Purpose = Literal["search", "cv"]


class ProfileMissingField(BaseModel):
    key: str
    label: str
    link: str


class ProfileCompletenessOut(BaseModel):
    missing: list[ProfileMissingField] = []
    message: str | None = None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _filled(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list | tuple):
        return any(_filled(v) for v in value)
    return value is not None and value is not False


def _has_item(items: Any, *keys: str) -> bool:
    return isinstance(items, list) and any(_filled(_dict(item).get(k)) for item in items for k in keys)


_CONSEQUENCE = {"search": "i punteggi degli annunci saranno bassi.",
                "cv": "il CV conterrà solo ciò che c'è nel profilo (l'AI non inventa)."}


def completeness(preferences: Any, sheet: Any, purpose: Purpose) -> ProfileCompletenessOut:
    prefs, sheet = _dict(preferences), _dict(sheet)
    basics = _dict(sheet.get("basics"))
    checks: list[tuple[str, str, str, bool]] = []
    if purpose == "search":
        checks += [("roles", "ruoli cercati", "/preferenze", _filled(prefs.get("roles_wanted"))),
                   ("zone", "zona", "/preferenze",
                    _filled(prefs.get("zone")) or _filled(_dict(basics.get("location")).get("city")))]
    else:
        checks.append(("name", "nome", "/profilo?modifica=basics", _filled(basics.get("name"))))
    checks.append(("work", "esperienze", "/profilo?modifica=work", _has_item(sheet.get("work"), "position", "name")))
    if purpose == "cv":
        checks.append(("education", "studi", "/profilo?modifica=education",
                       _has_item(sheet.get("education"), "institution", "area", "studyType")))
    checks.append(("skills", "competenze", "/profilo?modifica=skills", _has_item(sheet.get("skills"), "name", "keywords")))
    missing = [ProfileMissingField(key=k, label=label, link=link) for k, label, link, ok in checks if not ok]
    if not missing:
        return ProfileCompletenessOut()
    names = ", ".join(m.label for m in missing)
    return ProfileCompletenessOut(missing=missing, message=f"Mancano: {names} — {_CONSEQUENCE[purpose]}")
