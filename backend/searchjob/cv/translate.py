"""CV in inglese fedele all'originale (spec CV e colloqui §5).

Il Redattore traduce la scheda pseudonimizzata (via `run_role`); date e strutture si copiano, mai si
traducono. Poi due controlli: numeri e anni identici campo per campo (locale) e confronto dei fatti del
Revisore. Ogni differenza blocca il file («Serve intervento»). Cache sull'hash della scheda di partenza."""

import hashlib
import json
import re
from typing import Any

from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv.fidelity import FidelityError, Violation
from searchjob.cv.models import CvTranslation
from searchjob.profiles.sheet import Sheet

_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_EN = {"the", "and", "with", "for", "our", "you", "we", "are", "of", "is", "experience", "will", "your", "looking"}
_IT = {"il", "la", "e", "con", "per", "di", "che", "un", "una", "della", "nella", "nostra", "esperienza", "siamo"}


def is_english(text: str) -> bool:
    """Lingua dell'annuncio, in locale: più parole frequenti inglesi che italiane."""
    words = re.findall(r"[a-zà-ù]+", (text or "").lower())
    en, it = sum(w in _EN for w in words), sum(w in _IT for w in words)
    return en >= 3 and en >= 2 * it  # margine netto: niente CV in inglese a un'azienda italiana


def _numbers(text: str | None) -> list[str]:
    return sorted(n.replace(",", ".") for n in _NUM.findall(text or ""))


def _pairs(master: Sheet, english: Sheet) -> list[tuple[str, str | None, str | None]]:
    pairs = [("profilo", master.basics.summary, english.basics.summary), ("titolo", master.basics.label,
                                                                        english.basics.label)]
    for i, (a, b) in enumerate(zip(master.work, english.work, strict=False)):
        pairs += [(f"esperienza {i + 1}", a.position, b.position), (f"esperienza {i + 1}", a.summary, b.summary)]
        pairs += [(f"esperienza {i + 1}", x, y) for x, y in zip(a.highlights, b.highlights, strict=False)]
    pairs += [("competenze", a.name, b.name) for a, b in zip(master.skills, english.skills, strict=False)]
    pairs += [("certificati", a.name, b.name) for a, b in zip(master.certificates, english.certificates, strict=False)]
    return pairs


def check_numbers(master: Sheet, english: Sheet) -> list[Violation]:
    """Numeri, anni e percentuali identici in ogni campo tradotto; nessun elemento in più dell'originale."""
    found = [Violation("traduzione", f"{where}: «{a}» → «{b}» (numeri o date diversi)")
             for where, a, b in _pairs(master, english) if _numbers(a) != _numbers(b)]
    for i, (a, b) in enumerate(zip(master.work, english.work, strict=False)):
        if len(b.highlights) > len(a.highlights):
            found.append(Violation("traduzione", f"esperienza {i + 1}: punti in più rispetto all'originale"))
    for a, b in zip(master.education, english.education, strict=False):  # «Diploma (diploma)»: stessi numeri
        for x, y in ((a.studyType, b.studyType), (a.area, b.area)):
            if set(_numbers(x)) != set(_numbers(y)):
                found.append(Violation("traduzione", f"istruzione: «{x}» → «{y}» (numeri o date diversi)"))
    return found


def _apply(master: Sheet, out: dict[str, Any]) -> Sheet:
    data = master.model_dump(mode="json")
    for key in ("label", "summary"):  # vuoto nell'originale resta vuoto: l'AI non lo scrive
        if data["basics"].get(key):
            data["basics"][key] = out.get(key) or data["basics"][key]
    for index, items in (out.get("highlights") or {}).items():
        if str(index).isdigit() and int(index) < len(data["work"]):
            data["work"][int(index)]["highlights"] = [str(h) for h in items]
    extra = out.get("traduzione") or {}
    for item, tr in zip(data["work"], extra.get("work") or [], strict=False):
        item["position"] = tr.get("position") or item.get("position")
        item["summary"] = tr.get("summary") or item.get("summary")
    for item, tr in zip(data["education"], extra.get("education") or [], strict=False):
        for key in ("studyType", "area"):
            original, translated = item.get(key), tr.get(key)
            if original and translated and original.lower() not in translated.lower():
                item[key] = f"{original} ({translated})"  # titolo italiano con la traduzione tra parentesi
    for item, name in zip(data["skills"], extra.get("skills") or out.get("skills_order") or [], strict=False):
        item["name"] = name or item.get("name")
    for item, name in zip(data["certificates"], extra.get("certificates") or [], strict=False):
        item["name"] = name or item.get("name")
    return Sheet.model_validate(data)


def translate_sheet(session: Session, profile: Any, master: Sheet) -> Sheet:
    payload = master.model_dump(mode="json", exclude_none=True)
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    if cached := session.get(CvTranslation, key):
        return Sheet.model_validate(cached.sheet)
    out = run_role("redattore_cv", {"compito": "traduzione", "scheda": payload},
                   profile_id=profile.id, session=session, skills=["traduzione"])
    english = _apply(master, out)
    if violations := check_numbers(master, english):
        agent_errors.record(session, "redattore_cv", "cv_non_fedele", "Traduzione: " + agent_errors.describe(violations),
                            profile_id=profile.id)
        raise FidelityError(violations)
    review = run_role("revisore", {"compito": "traduzione", "originale": payload,
                                   "traduzione": english.model_dump(mode="json", exclude_none=True)},
                      profile_id=profile.id, session=session, skills=["traduzione"])
    differences = [f for f in review.get("findings") or [] if f.get("kind") == "traduzione_diversa"]
    if differences:
        agent_errors.record(session, "redattore_cv", "cv_non_fedele",
                            f"Traduzione diversa dall'originale in {len(differences)} punti", profile_id=profile.id)
        raise FidelityError([Violation("traduzione", str(f.get("message"))) for f in differences])
    session.add(CvTranslation(source_hash=key, profile_id=profile.id, sheet=english.model_dump(mode="json")))
    session.commit()
    return english
