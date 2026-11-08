# Ispirato a Resume-Matcher/apps/backend/app/services/ats.py e text_match.py (punteggio deterministico)
"""Punteggio ATS senza AI: quante parole chiave dei requisiti compaiono nella scheda."""

import re
import unicodedata

from pydantic import BaseModel

from searchjob.jobs.models import JobPosting
from searchjob.profiles.sheet import Sheet

_STOP = {"di", "del", "della", "con", "per", "e", "in", "il", "la", "le", "un", "una", "a", "da", "o", "the", "and"}


class AtsResult(BaseModel):
    score: int
    matched: list[str]
    missing: list[str]


def _plain(text: str) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join(re.sub(r"[^\w+#]", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def _matches(keyword: str, corpus: str) -> bool:
    if re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", corpus):
        return True
    words = [w for w in keyword.split() if w not in _STOP and len(w) > 2]
    return bool(words) and all(re.search(rf"(?<!\w){re.escape(w)}", corpus) for w in words)


def ats_score(sheet: Sheet, job: JobPosting) -> AtsResult:
    corpus = _plain(sheet.model_dump_json())
    keywords = list(dict.fromkeys(_plain(r) for r in job.requirements if _plain(r)))
    matched = [k for k in keywords if _matches(k, corpus)]
    missing = [k for k in keywords if k not in matched]
    keyword_part = 100 * len(matched) / len(keywords) if keywords else 50
    title_words = [w for w in _plain(job.title or "").split() if w not in _STOP and len(w) > 2]
    roles = _plain(" ".join([sheet.basics.label or ""] + [w.position or "" for w in sheet.work]))
    title_part = 100 * sum(1 for w in title_words if w in roles) / len(title_words) if title_words else 50
    return AtsResult(score=round(0.75 * keyword_part + 0.25 * title_part), matched=matched, missing=missing)
