# Adattato da Jobs_Applier_AI_Agent_AIHawk/src/aihawk/key.sql (chiave canonica dal link),
# career-ops/fingerprint-core.mjs (SimHash a 64 bit su shingle di 3 parole) e
# JobRadar/jobradar/sources/email_alerts.py (regex degli ID annuncio dei portali)
"""Deduplica tra fonti: ID nativi, chiave canonica del link, somiglianza di azienda e titolo, SimHash."""

import hashlib
import re
from datetime import UTC, datetime
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlmodel import Session, select

from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.sources import normalize
from searchjob.jobs.sources.base import RawJob
from searchjob.profiles import normalize_name

AGGREGATORS = Path(__file__).resolve().parents[3] / "data-static" / "aggregator-domains.txt"
TITLE_SIMILARITY = 0.85
MAX_HAMMING = 3
FINGERPRINT_MIN_TEXT = 200

_NATIVE = (
    ("linkedin", re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?]*-)?(\d+)", re.I)),
    ("indeed", re.compile(r"indeed\.[a-z.]+/.*[?&](?:jk|vjk)=([a-f0-9]+)", re.I)),
    ("glassdoor", re.compile(r"glassdoor\.[a-z.]+/.*[?&](?:jobListingId|jl)=(\d+)", re.I)),
)
_TRACKING = re.compile(r"[?&](utm_[a-z]+|gh_src|source|src|ref|lever-[a-z-]+|trk|jobpipeline)=[^&#]*", re.I)


@lru_cache
def _aggregators() -> frozenset[str]:
    lines = AGGREGATORS.read_text(encoding="utf-8").splitlines()
    return frozenset(line.split()[0].lower() for line in lines if line.strip() and not line.startswith("#"))


def is_aggregator(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in _aggregators())


def native_id(url: str | None) -> str | None:
    for board, pattern in _NATIVE:
        if url and (m := pattern.search(url)):
            return f"{board}:{m.group(1).lower()}"
    return None


def _posting_link(url: str) -> str:
    link = re.sub(r"^https?://(www\.)?", "", url, flags=re.I)
    link = _TRACKING.sub("", link)
    link = re.sub(r"^([^?#]*?)(/apply|/application|/)?([?#].*)?$", r"\1\3", link)
    link = re.sub(r"^([^?]*)&", r"\1?", link)  # il primo parametro rimasto torna dopo "?"
    return link.lower().rstrip("?")


def canonical_key(url: str | None) -> str | None:
    """Chiave del link: lo stesso annuncio sotto due link ha una sola chiave. None per gli aggregatori."""
    if not url or is_aggregator(url):
        return None
    link = _posting_link(url)
    if m := re.match(r"^([a-z0-9-]+)\.wd[0-9]+\.myworkdayjobs\.com/.*_([^_/]+)$", link):
        return f"workday:{m.group(1)}:{m.group(2)}"
    if m := re.match(r"^wd[0-9]+\.myworkdaysite\.com/(?:.*/)?recruiting/([^/]+)/.*_([^_/]+)$", link):
        return f"workday:{m.group(1)}:{m.group(2)}"
    if re.match(r"^(jobs|careers|api)\.smartrecruiters\.com/", link) and (
            m := re.search(r"/([0-9]{12,})(?:-|/|$|\?)", link)):
        return f"smartrecruiters:{m.group(1)}"
    return re.sub(r"^(job-boards|boards)(\.eu)?\.greenhouse\.io/", "greenhouse.io/", link) or None


def identity(job: JobPosting) -> str | None:
    return getattr(job, "external_id", None) or native_id(job.url) or canonical_key(job.url)


def _normalize_text(text: str) -> str:
    text = re.sub(r"<[^>]*>|&[a-z#0-9]+;|https?://\S+", " ", text.lower())
    return " ".join(re.sub(r"[^\w]+", " ", text).replace("_", " ").split())


def simhash(text: str | None) -> int:
    """SimHash a 64 bit (senza segno) delle descrizioni; 0 se il testo è troppo corto."""
    normalized = _normalize_text(text or "")
    tokens = normalized.split(" ")
    if len(normalized) < FINGERPRINT_MIN_TEXT or len(tokens) < 3:
        return 0
    weights = [0] * 64
    for i in range(len(tokens) - 2):
        digest = int.from_bytes(hashlib.sha1(" ".join(tokens[i:i + 3]).encode()).digest()[:8], "big")
        for bit in range(64):
            weights[bit] += 1 if digest >> (63 - bit) & 1 else -1
    return sum(1 << (63 - bit) for bit in range(64) if weights[bit] > 0)


def near_duplicate(a: int, b: int) -> bool:
    return bool(a and b) and (a ^ b).bit_count() <= MAX_HAMMING


def _to_signed(h: int) -> int | None:
    return (h - (1 << 64) if h >= 1 << 63 else h) if h else None


def _to_unsigned(h: int | None) -> int:
    return (h + (1 << 64) if h < 0 else h) if h else 0


def _title(text: str | None) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", (text or "").lower()).split())


def _similar(a: JobPosting, b: JobPosting) -> bool:
    """Stessa azienda, titolo molto simile e stesso comune (o comune mancante)."""
    company_a, company_b = normalize_name(a.company), normalize_name(b.company)
    title_a, title_b = _title(a.title), _title(b.title)
    if not (company_a and company_a == company_b and title_a and title_b):
        return False
    place_ok = not (a.comune and b.comune) or a.comune.lower() == b.comune.lower()
    return place_ok and SequenceMatcher(None, title_a, title_b).ratio() >= TITLE_SIMILARITY


def same_job(a: JobPosting, b: JobPosting) -> bool:
    ida, idb = identity(a), identity(b)
    if ida and ida == idb:
        return True
    return _similar(a, b) or near_duplicate(simhash(a.description), simhash(b.description))


def merge(primary: JobPosting, other: JobPosting) -> JobPosting:
    data = primary.model_dump()
    for key, value in other.model_dump().items():
        if data.get(key) in (None, "", []):
            data[key] = value
    if len(other.description or "") > len(primary.description or ""):
        data["description"] = other.description
    return JobPosting(**data)


def _posted(value: str | None) -> datetime | None:
    """Data di pubblicazione sempre con fuso orario (SQLModel rifiuta le date «naive»)."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None
    except ValueError:
        return None
    return parsed.replace(tzinfo=UTC) if parsed and parsed.tzinfo is None else parsed


LOCAL_KEYS = ("attachments", "concorso")  # chiavi di `Job.data` scritte dall'app, non dalla fonte


def _apply(job: Job, posting: JobPosting, keys: set[str], best_key: str | None, fp: int) -> None:
    data: dict[str, Any] = posting.model_dump()
    data["keys"] = sorted(keys)
    # dati calcolati sul PC dopo il primo arrivo (allegati trovati, requisiti del bando): la fonte non li ha
    data |= {k: (job.data or {})[k] for k in LOCAL_KEYS if k in (job.data or {})}
    job.data = data
    job.url = job.url or posting.url
    job.canonical_key = job.canonical_key or best_key
    job.fingerprint = _to_signed(fp) or job.fingerprint
    job.posted_at = job.posted_at or _posted(posting.posted_at)


class _Known:
    """Annuncio già noto con chiavi e SimHash calcolati una volta sola."""

    def __init__(self, job: Job, posting: JobPosting, keys: set[str], fp: int) -> None:
        self.job, self.posting, self.keys, self.fp = job, posting, keys, fp


def valid_url(url: str | None) -> str | None:
    """L'URL se è un indirizzo web leggibile, altrimenti None (un link malformato non ferma la ricerca)."""
    try:
        parts = urlsplit(url or "")
        _ = parts.port  # porta non numerica: ValueError
    except ValueError:
        return None
    return url if parts.scheme in ("http", "https") and parts.hostname else None


class KnownJobs(list[_Known]):
    """Annunci già noti del profilo, caricati una volta per ricerca e condivisi fra le fonti (P9)."""

    loaded: bool = False


def upsert_jobs(session: Session, profile: Any, raws: list[RawJob],
                source_id: Any = None, known: KnownJobs | None = None) -> tuple[list[Job], int]:
    """Inserisce gli annunci nuovi e unisce i doppioni (anche con quelli già salvati).
    Prima si cercano chiavi uguali su tutti, poi somiglianza e SimHash (già calcolato e salvato).
    `known`: elenco condiviso fra più chiamate della stessa ricerca, così gli annunci si leggono una volta."""
    known = known if known is not None else KnownJobs()
    if not known.loaded:
        jobs = session.exec(select(Job).where(Job.profile_id == profile.id)).all()
        known.extend(_Known(j, JobPosting(**j.data), set(j.data.get("keys") or []), _to_unsigned(j.fingerprint))
                     for j in jobs)
        known.loaded = True
    new: list[Job] = []
    merged = 0
    for raw in raws:
        if raw.url and valid_url(raw.url) is None:
            raw = raw.model_copy(update={"url": None})
        posting = normalize(raw)
        ordered = [k for k in (raw.external_id, native_id(raw.url), canonical_key(raw.url)) if k]
        posting_keys = set(ordered)
        fp = simhash(posting.description)
        match = next((e for e in known if posting_keys & e.keys), None) or next(
            (e for e in known if _similar(e.posting, posting) or near_duplicate(e.fp, fp)), None)
        if match:
            combined = merge(match.posting, posting)
            dates = {*match.posting.posted_dates, *([match.posting.posted_at] if match.posting.posted_at else []),
                     *([posting.posted_at] if posting.posted_at else [])}
            combined.posted_dates = sorted(d[:10] for d in dates)[-20:]  # ripubblicazioni (annunci fantasma)
            if combined.description != match.posting.description:
                match.fp = fp
            match.posting, match.keys = combined, match.keys | posting_keys
            _apply(match.job, combined, match.keys, ordered[0] if ordered else None, match.fp)
            job = match.job
            merged += 1
        else:
            if posting.posted_at:
                posting.posted_dates = [posting.posted_at[:10]]
            job = Job(profile_id=profile.id, source=raw.source_kind, source_id=source_id, url=raw.url)
            _apply(job, posting, posting_keys, ordered[0] if ordered else None, fp)
            from searchjob.jobs.backfill import (
                enrich,  # import ritardato: mansione e requisiti, senza AI
            )

            enrich(job)
            known.append(_Known(job, posting, posting_keys, fp))
            new.append(job)
        session.add(job)
    session.commit()
    for job in new:
        session.refresh(job)
    return new, merged
