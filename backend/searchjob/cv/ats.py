# Adattato da Resume-Matcher/apps/backend/app/services/ats.py (Apache-2.0): pesi, titolo, sezioni, consigli
"""Punteggio ATS del CV per un annuncio (spec Fase 11 §E.1), senza AI: come lo vede un filtro online."""

import re
import unicodedata

from pydantic import BaseModel

from searchjob.profiles.sheet import Sheet

WEIGHTS = {"parole": 0.40, "competenze": 0.20, "titolo": 0.15, "sezioni": 0.15, "date": 0.10}
TITLE_IN_HEADLINE, TITLE_IN_SUMMARY, TITLE_OVERLAP_MAX = 100.0, 75.0, 50.0
_STOP = {"di", "del", "della", "con", "per", "e", "in", "il", "la", "le", "un", "una", "a", "da", "o", "the", "and",
         "ai", "al", "alla", "agli", "dei", "delle"}
_BULLET = re.compile(r"^\s*(?:[-•*·▪●]|\d+[.)])\s*(.+)$", re.M)
_LEAD = re.compile(r"^(?:esperienza|conoscenza|capacita|disponibilita|uso|utilizzo|competenza|competenze|"
                   r"possesso|pregressa)(?:\s+(?:con|in|di|del|della|dei|delle|ai|al|alla|a|per|nel|nella))*\s+",
                   re.I)
MAX_KEYWORD_WORDS = 5


class AtsTarget(BaseModel):
    title: str | None = None
    keywords: list[str] = []


class AtsReport(BaseModel):
    score: int
    parts: dict[str, float | None]
    matched: list[str]
    missing: list[str]
    tips: list[str]


def plain(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join(re.sub(r"[^\w+#]", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def _found(keyword: str, corpus: str) -> bool:
    if re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", corpus):
        return True
    words = [w for w in keyword.split() if w not in _STOP and len(w) > 2]
    return bool(words) and all(re.search(rf"(?<!\w){re.escape(w)}", corpus) for w in words)


def _skills_text(sheet: Sheet) -> str:
    parts = [s.name or "" for s in sheet.skills] + [k for s in sheet.skills for k in (s.keywords or [])]
    parts += [a.nome or "" for a in sheet.attestati] + [c.name or "" for c in sheet.certificates]
    parts += [f"patente {' '.join(p.categorie)}" for p in sheet.patenti] + [lg.language or "" for lg in sheet.languages]
    return plain(" ".join(parts))


def cv_text(sheet: Sheet) -> str:
    """Il testo che un filtro legge nel CV, in minuscolo e senza accenti."""
    b = sheet.basics
    parts = [b.label or "", b.summary or ""]
    for w in sheet.work:
        parts += [w.position or "", w.name or "", w.summary or "", *(w.highlights or [])]
    for e in sheet.education:
        parts += [e.studyType or "", e.area or "", e.institution or ""]
    return plain(" ".join(parts)) + " " + _skills_text(sheet)


def _title(sheet: Sheet, title: str | None) -> float | None:
    role = plain(title)
    if not role:
        return None
    if _found(role, plain(sheet.basics.label)):
        return TITLE_IN_HEADLINE
    if _found(role, plain(sheet.basics.summary)):
        return TITLE_IN_SUMMARY
    tokens = {w for w in role.split() if w not in _STOP and len(w) > 2}
    headline = set(plain(sheet.basics.label).split())
    return round(len(tokens & headline) / len(tokens) * TITLE_OVERLAP_MAX, 1) if tokens else 0.0


def _sections(sheet: Sheet) -> float:
    b = sheet.basics
    found = [bool(b.email or b.phone), bool(b.summary), bool(sheet.work), bool(sheet.education),
             bool(sheet.skills or sheet.attestati or sheet.patenti)]
    return round(100 * sum(found) / len(found), 1)


def _dates(sheet: Sheet) -> float | None:
    if not sheet.work:
        return None
    return round(100 * sum(1 for w in sheet.work if w.startDate) / len(sheet.work), 1)


def _tips(parts: dict[str, float | None], title: str | None, missing: list[str]) -> list[str]:
    tips: list[str] = []
    if parts["titolo"] is not None and parts["titolo"] < TITLE_IN_HEADLINE:
        tips.append(f"Scrivi il titolo dell'annuncio «{title}» nel titolo del CV: i filtri cercano il ruolo alla "
                    "lettera, i sinonimi non contano.")
    if missing and (parts["parole"] or 0) < 80:
        tips.append(f"Mancano parole dell'annuncio: {', '.join(missing[:5])}. Aggiungi quelle che sai fare davvero "
                    "(«Lo so fare»).")
    if parts["competenze"] is not None and parts["competenze"] < 60:
        tips.append("Metti nelle competenze gli strumenti e le abilitazioni richiesti, scritti come nell'annuncio.")
    if parts["sezioni"] is not None and parts["sezioni"] < 100:
        tips.append("Servono contatti (email o telefono), profilo, esperienze, istruzione e competenze: i filtri "
                    "cercano queste sezioni.")
    if parts["date"] is not None and parts["date"] < 100:
        tips.append("Aggiungi le date (MM/AAAA) a tutte le esperienze: senza, i filtri non contano gli anni.")
    return tips or ["Il CV è allineato all'annuncio: aggiungi numeri e risultati alle esperienze."]


def ats_report(sheet: Sheet, target: AtsTarget) -> AtsReport:
    corpus, skills = cv_text(sheet), _skills_text(sheet)
    keywords = list(dict.fromkeys(k for k in (plain(x) for x in target.keywords) if k))
    matched = [k for k in keywords if _found(k, corpus)]
    missing = [k for k in keywords if k not in matched]
    parts: dict[str, float | None] = {
        "parole": round(100 * len(matched) / len(keywords), 1) if keywords else None,
        "competenze": round(100 * sum(_found(k, skills) for k in keywords) / len(keywords), 1) if keywords else None,
        "titolo": _title(sheet, target.title),
        "sezioni": _sections(sheet),
        "date": _dates(sheet),
    }
    scored = {k: v for k, v in parts.items() if v is not None}
    weight = sum(WEIGHTS[k] for k in scored)
    score = round(sum(v * WEIGHTS[k] for k, v in scored.items()) / weight) if weight else 0
    return AtsReport(score=score, parts=parts, matched=matched, missing=missing,
                     tips=_tips(parts, target.title, missing))


def _requirement_keyword(req: dict) -> str | None:
    value = str(req.get("valore") or "").strip()
    if not value:
        return None
    if req.get("tipo") == "patente":
        return f"patente {value}"
    return value.split()[0] if req.get("tipo") == "lingua" else value


def target_from_text(text: str) -> AtsTarget:
    """Annuncio incollato: il titolo è la prima riga breve, le parole chiave dai punti elenco e dai requisiti."""
    from searchjob.jobs.requirements import extract_requirements

    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    title = lines[0] if lines and len(lines[0]) <= 80 else None
    keywords = []
    for m in _BULLET.finditer(text or ""):
        phrase = _LEAD.sub("", plain(m.group(1)))
        if phrase and len(phrase.split()) <= MAX_KEYWORD_WORDS:
            keywords.append(phrase)
    keywords += [k for k in (_requirement_keyword(r) for r in extract_requirements(text or "")[0]) if k]
    return AtsTarget(title=title, keywords=list(dict.fromkeys(keywords)))


def target_from_job(data: dict) -> AtsTarget:
    """Annuncio salvato: titolo e requisiti estratti all'analisi."""
    return AtsTarget(title=data.get("title"), keywords=[str(r) for r in data.get("requirements") or []])
