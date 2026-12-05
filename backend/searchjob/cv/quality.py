"""Controlli di qualità del CV senza AI (spec CV e colloqui §3): punteggio 0–100 e suggerimenti.

I suggerimenti sono informativi: l'utente può chiedere al Redattore di applicarli (con verifica di fedeltà).
I buchi tra un lavoro e l'altro sono calcolati sull'unione degli intervalli e non tolgono punti."""

import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from searchjob.core import clock
from searchjob.profiles import Sheet

RULES = Path(__file__).parent / "data" / "quality_rules.yaml"
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?:\+?\d[\d\s./-]{7,}\d)")
_DATE = re.compile(r"(\d{4})(?:-(\d{1,2}))?")


@lru_cache(maxsize=1)
def rules() -> dict[str, Any]:
    return yaml.safe_load(RULES.read_text(encoding="utf-8"))


@dataclass
class Suggestion:
    kind: str
    text: str
    where: str = ""


@dataclass
class QualityReport:
    score: int
    suggestions: list[Suggestion] = field(default_factory=list)


def _month(value: str | None, today: date) -> int | None:
    """Mese progressivo (anno*12+mese) da «2020-01», «2020» o «present»."""
    if not value:
        return None
    if value.strip().lower() in ("present", "presente", "oggi", "in corso"):
        return today.year * 12 + today.month - 1
    m = _DATE.match(value.strip())
    return int(m.group(1)) * 12 + (int(m.group(2) or 1) - 1) if m else None


def _date_checks(sheet: Sheet, today: date) -> list[Suggestion]:
    out: list[Suggestion] = []
    spans: list[tuple[int, int, str]] = []
    for w in sheet.work:
        start, end = _month(w.startDate, today), _month(w.endDate, today) or _month("present", today)
        name = w.position or w.name or "esperienza"
        if start is None or end is None:
            continue
        if end < start:
            out.append(Suggestion("date", f"«{name}»: la data di fine è prima di quella di inizio", name))
            continue
        spans.append((start, end, name))
    spans.sort()
    longest: tuple[int, str] | None = None  # fine più lontana finora, con il suo nome
    for start, end, name in spans:
        if longest and start < longest[0]:
            out.append(Suggestion("date", f"«{longest[1]}» e «{name}» hanno date sovrapposte: verifica o spiega "
                                          "(es. lavoro part-time)", name))
        if longest is None or end > longest[0]:
            longest = (end, name)
    merged_end = None
    for start, end, name in spans:  # buchi sull'unione degli intervalli
        if merged_end is not None and start - merged_end > rules()["buco_mesi"]:
            months = start - merged_end
            out.append(Suggestion("buco", f"Periodo di {months} mesi senza esperienze prima di «{name}»: "
                                          "se vuoi, spiegalo (studio, famiglia, formazione)", name))
        merged_end = end if merged_end is None else max(merged_end, end)
    return out


def _text_checks(sheet: Sheet) -> list[Suggestion]:
    r = rules()
    out: list[Suggestion] = []
    texts = [("profilo", sheet.basics.summary or ""), ("titolo", sheet.basics.label or "")]
    texts += [(w.position or w.name or "esperienza", h) for w in sheet.work for h in w.highlights]
    for where, text in texts:
        low = text.lower()
        out += [Suggestion("cliche", f"«{c}» è un cliché: sostituiscilo con un fatto concreto", where)
                for c in r["cliche"] if re.search(rf"(?<!\w){re.escape(c)}(?!\w)", low)]
        out += [Suggestion("debole", f"«{weak}» è una frase debole: prova con «{better}»", where)
                for weak, better in r["deboli"].items() if weak in low]
    for w in sheet.work:
        for h in w.highlights:
            where = w.position or w.name or "esperienza"
            if not re.search(r"\d", h):
                out.append(Suggestion("senza_numeri", "Punto senza numeri: aggiungi un risultato misurabile "
                                                      "(quantità, percentuale, tempo)", where))
            if len(h) > r["max_punto"]:
                out.append(Suggestion("lungo", f"Punto di {len(h)} caratteri: accorcialo sotto i {r['max_punto']}",
                                      where))
    return out


def quality(sheet: Sheet, rendered_text: str | None, today: date | None = None) -> QualityReport:
    today = today or clock.today_rome()
    suggestions: list[Suggestion] = []
    if not sheet.work and not (sheet.basics.summary or "").strip():
        suggestions.append(Suggestion("vuoto", "Il CV è vuoto: aggiungi almeno un'esperienza o un profilo"))
    suggestions += _text_checks(sheet) + _date_checks(sheet, today)
    if rendered_text is not None:
        if not _EMAIL.search(rendered_text):
            suggestions.append(Suggestion("contatti", "Nel CV finale manca l'email"))
        if not _PHONE.search(rendered_text):
            suggestions.append(Suggestion("contatti", "Nel CV finale manca il telefono"))
    penalty = 0
    for kind, cost in rules()["penalita"].items():
        count = sum(1 for s in suggestions if s.kind == kind)
        penalty += min(count * cost["per"], cost["max"])
    return QualityReport(max(0, 100 - penalty), suggestions)
