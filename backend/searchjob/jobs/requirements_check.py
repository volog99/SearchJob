"""Confronto di un requisito dell'annuncio con la scheda (spec Annunci affidabili §4, Dashboard §4.3).
«missing» solo quando la scheda ha il dato e non basta; se il dato manca o non si può escludere: «unknown»."""

import re
import unicodedata
from typing import Any, Literal

from searchjob.profiles.sheet import Sheet

Status = Literal["ok", "missing", "unknown"]
# patenti che ne includono altre (chi ha la C ha anche la B)
_IMPLIES = {"BE": {"B"}, "C1": {"B"}, "C": {"B", "C1"}, "CE": {"B", "C", "C1", "BE"}, "D1": {"B"},
            "D": {"B", "D1"}, "DE": {"B", "D", "D1", "BE"}, "A2": {"A1", "AM"}, "A": {"A1", "A2", "AM"}}
_EDU = [(r"dottorat|phd", 6), (r"magistrale|specialistic|vecchio ordinamento|master", 5),
        (r"laurea|triennal|bachelor", 4), (r"diploma|maturit|perito|liceo|istituto tecnico", 3),
        (r"qualifica|professionale|iefp", 2), (r"licenza media|scuola media|terza media", 1)]
_CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"]


def _fold(text: Any) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _edu_level(text: str) -> int | None:
    folded = _fold(text)
    return next((level for pattern, level in _EDU if re.search(pattern, folded)), None)


def _cefr(text: str) -> int | None:
    folded = _fold(text)
    if re.search(r"madrelingua|native|nativ", folded):
        return 6
    m = re.search(r"\b([abc][12])\b", folded)
    return _CEFR.index(m.group(1).upper()) + 1 if m else None


_LANGS = {"english": "inglese", "french": "francese", "francais": "francese", "german": "tedesco",
          "deutsch": "tedesco", "spanish": "spagnolo", "espanol": "spagnolo", "portuguese": "portoghese",
          "russian": "russo", "chinese": "cinese", "arabic": "arabo", "italian": "italiano"}


def _language(text: str) -> str:
    """Nome della lingua in italiano, senza «lingua» né livello: «English» = «lingua inglese»."""
    words = [w for w in re.findall(r"[a-z]+", _fold(text)) if w not in ("lingua", "conoscenza", "della", "livello")]
    word = words[0] if words else ""
    return _LANGS.get(word, word)


def check_requirement(req: dict[str, Any], sheet: Sheet) -> Status:
    kind, value = _fold(req.get("tipo")), str(req.get("valore") or "")
    alternatives = [a for a in re.split(r"\s+(?:o|oppure|or)\s+|\s*/\s*", value) if a.strip()]
    if kind in ("patente", "titolo") and len(alternatives) > 1:  # «diploma o laurea»: basta la più bassa
        results = [check_requirement({**req, "valore": a}, sheet) for a in alternatives]
        return "ok" if "ok" in results else "missing" if all(r == "missing" for r in results) else "unknown"
    if kind == "patente":
        held = {c.upper() for p in sheet.patenti for c in p.categorie}
        if not held:
            return "unknown"
        held |= {x for c in held for x in _IMPLIES.get(c, set())}
        wanted = {c.upper() for c in re.findall(r"\b(AM|A1|A2|A|BE|B|C1E|C1|CE|C|D1E|D1|DE|D|CQC)\b", value.upper())}
        wanted.discard("CQC")  # la CQC è un'abilitazione, non una categoria
        return "ok" if wanted and wanted <= held else ("missing" if wanted else "unknown")
    if kind == "titolo":
        need = _edu_level(value)
        have = [lvl for e in sheet.education if (lvl := _edu_level(f"{e.studyType or ''} {e.area or ''}"))]
        if need is None or not have:
            return "unknown"
        return "ok" if max(have) >= need else "missing"
    if kind == "lingua":
        name = _language(re.sub(r"\b[abcABC][12]\b", "", value))
        need = _cefr(value)
        spoken = [lang for lang in sheet.languages if name and _language(lang.language) == name]
        if not spoken or need is None:
            return "unknown" if not sheet.languages or need is None else "missing"
        have = max((_cefr(lang.fluency or "") or 0) for lang in spoken)
        return "ok" if have >= need else ("missing" if have else "unknown")
    # abilitazioni, permessi e altro: si conferma solo se presente, non si esclude mai
    owned = " ".join(_fold(x.name) for x in [*sheet.certificates, *sheet.skills])
    return "ok" if value and _fold(value) in owned else "unknown"
