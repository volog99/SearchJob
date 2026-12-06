"""Suggerimenti del Profilo (F34): ciò che conviene caricare, confermare o imparare, in un solo elenco.

Riunisce le lacune ricorrenti degli annunci (`jobs.learning.recurring_gaps`) e i controlli del CV senza AI
(`cv.quality`): li calcola chi chiama (la rotta), così questo modulo non importa gli interni di `jobs` e `cv`.
Ogni voce dice perché, quanto pesa e cosa fare; non scrive mai nulla nel profilo. «Non mi interessa» si ricorda per
profilo in `Profile.learned["suggestions_off"]` (si cancella insieme al profilo)."""

import re
import unicodedata
from collections.abc import Collection, Sequence
from typing import Any, Literal, Protocol

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.profiles.models import Profile

Weight = Literal["alto", "medio", "basso", "nessuno"]
OFF_KEY = "suggestions_off"
MAX_OFF = 200  # tetto alle voci nascoste: `learned` non cresce senza limite
HEAVY_AFTER = 5  # annunci in cui la lacuna torna: da qui in poi pesa molto
_DOCUMENT = re.compile(r"\b(patent\w*|attestat\w*|certificat\w*|abilitazion\w*)", re.IGNORECASE)
_WEIGHT_TEXT: dict[str, str] = {
    "alto": "Pesa molto: torna in tanti annunci",
    "medio": "Pesa abbastanza: torna in qualche annuncio",
    "basso": "Pesa poco: aiuta il CV",
    "nessuno": "Non cambia il punteggio: rende il CV più preciso",
}
_ORDER: list[str] = ["alto", "medio", "basso", "nessuno"]
_CV_WEIGHT_TEXT = {  # i controlli del CV non dipendono dagli annunci: niente «torna in qualche annuncio»
    "medio": "Pesa abbastanza: senza questo il CV resta povero",
    "alto": "Pesa molto: senza questo il CV non regge",
}
_CV_WEIGHT: dict[str, Weight] = {"date": "nessuno", "buco": "nessuno", "vuoto": "medio", "contatti": "basso"}
_ACRONYMS = {"sap", "haccp", "cqc", "pes", "pav", "ple", "ecdl", "erp", "crm", "cad", "gps", "rspp", "rls", "adr"}


class CourseLink(BaseModel):
    name: str
    url: str


class GapLike(Protocol):
    """Una lacuna ricorrente (`jobs.learning.Gap`): chi chiama passa il risultato di `recurring_gaps`."""

    skill: str
    count: int
    courses: Any


class CvTipLike(Protocol):
    """Un controllo del CV (`cv.quality.Suggestion`)."""

    kind: str
    text: str
    where: str


class Improvement(BaseModel):
    id: str
    kind: Literal["lacuna", "documento", "cv"]
    title: str
    why: str
    weight: Weight
    weight_text: str
    action: Literal["corsi", "carica", "scheda"]
    gap: str | None = None  # competenza per cui cercare i corsi (solo al clic)
    courses: list[CourseLink] = []  # corsi già noti per la lacuna (indirizzi di ricerca, nessuna chiamata)
    where: str | None = None  # voce della scheda da aprire


def _slug(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.lower())
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in folded if not unicodedata.combining(c))).strip("-")


def title_of(skill: str) -> str:
    """«patente c» → «Patente C», «sap» → «SAP»: le lacune arrivano in minuscolo."""
    words = [w.upper() if len(w) == 1 or w.lower() in _ACRONYMS else w for w in skill.split()]
    text = " ".join(words)
    return text[:1].upper() + text[1:]


def dismissed(profile: Profile) -> list[str]:
    value = (profile.learned or {}).get(OFF_KEY)
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _set_dismissed(session: Session, profile: Profile, ids: list[str]) -> None:
    learned: dict[str, Any] = dict(profile.learned or {})
    learned[OFF_KEY] = ids
    profile.learned = learned  # assegnazione nuova: il JSON cambia davvero
    session.add(profile)
    session.commit()


def dismiss(session: Session, profile: Profile, item_id: str, known: Collection[str]) -> None:
    """Nasconde un suggerimento corrente (`known` = gli id che l'elenco mostra ora); altri id: ValueError."""
    current = dismissed(profile)
    if item_id in current:
        return
    if item_id not in known:
        raise ValueError("Suggerimento non trovato")
    _set_dismissed(session, profile, [*current, item_id][-MAX_OFF:])


def restore(session: Session, profile: Profile, item_id: str) -> None:
    current = dismissed(profile)
    if item_id in current:
        _set_dismissed(session, profile, [v for v in current if v != item_id])


def build(profile: Profile, gaps: Sequence[GapLike], cv_tips: Sequence[CvTipLike]) -> list[Improvement]:
    """Le voci non scartate, dalla più pesante; a pari peso l'ordine di arrivo."""
    out: list[Improvement] = []
    for gap in gaps:
        is_doc = bool(_DOCUMENT.search(gap.skill))
        weight: Weight = "alto" if gap.count >= HEAVY_AFTER else "medio"
        tail = " Se ce l'hai, caricalo: non lo scrivo io." if is_doc else " Se la conosci, aggiungila alla scheda."
        out.append(Improvement(
            id=f"{'documento' if is_doc else 'lacuna'}:{_slug(gap.skill)}",
            kind="documento" if is_doc else "lacuna", title=title_of(gap.skill),
            why=f"Richiesto in {gap.count} annunci degli ultimi 60 giorni e non è nella tua scheda." + tail,
            weight=weight, weight_text=_WEIGHT_TEXT[weight], action="carica" if is_doc else "corsi", gap=gap.skill,
            courses=[CourseLink(name=c.name, url=c.url) for c in gap.courses]))
    for tip in cv_tips:
        weight = _CV_WEIGHT.get(tip.kind, "basso")
        out.append(Improvement(id=f"cv:{tip.kind}:{_slug(tip.where or tip.text)}"[:120], kind="cv", title=tip.text,
                               why="Controllo del CV senza AI: non scrivo niente al posto tuo.", weight=weight,
                               weight_text=_CV_WEIGHT_TEXT.get(weight, _WEIGHT_TEXT[weight]), action="scheda",
                               where=tip.where or None))
    off = set(dismissed(profile))
    return sorted((i for i in out if i.id not in off), key=lambda i: _ORDER.index(i.weight))
