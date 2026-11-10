"""Lettera e CV per una candidatura spontanea (spec Candidature spontanee §2.2).

Modello di settore + 2–3 frasi dal sito dell'azienda (home e «Chi siamo», robots rispettato), con il sito
trattato come dato: ripulito, senza contatti né referenti, pseudonimizzato da `run_role`. Verifica di
fedeltà obbligatoria: se fallisce, nessun CV e nessun invio («Serve intervento»)."""

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from html import unescape
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.roles import ROLES_DIR
from searchjob.ai.runner import run_role
from searchjob.companies.models import Company
from searchjob.companies.sectors import sector as get_sector
from searchjob.cv.fidelity import check_fidelity
from searchjob.jobs.contacts import strip_contacts
from searchjob.privacy.sanitize import sanitize_external
from searchjob.profiles.sheet import Sheet

FOOTER = "Se preferisce non essere ricontattata, basta rispondere a questa email."
TEMPLATES = ROLES_DIR / "copywriter" / "templates" / "spontanea"
SITE_CHARS = 1500
_ABOUT = re.compile(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([^<]*)', re.I)
_ABOUT_WORDS = re.compile(r"chi\s+siamo|about|azienda|la\s+nostra\s+storia|storia", re.I)
_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")


@dataclass
class PreparedLetter:
    text: str
    cv_document_id: uuid.UUID | None
    fidelity_ok: bool
    reason: str = ""


def sector_template(key: str | None) -> str:
    path = TEMPLATES / f"{key}.md"
    return (path if path.exists() else TEMPLATES / "generico.md").read_text(encoding="utf-8").strip()


def _text(html: str) -> str:
    plain = re.sub(r"<(script|style|nav|footer)\b.*?</\1>", " ", html or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", plain))).strip()


# sito che non si legge (robots, rete assente, DNS, timeout, HTTP 4xx/5xx): la lettera si fa senza
_UNREADABLE = (PermissionError, OSError, ValueError, httpx.HTTPError)


def site_extract(domain: str | None, fetch: Callable[[str], str]) -> str | None:
    """Testo pubblico della home e della pagina «Chi siamo», senza contatti né istruzioni nascoste."""
    if not domain:
        return None
    home_url = f"https://{domain}/"
    try:
        home = fetch(home_url)
    except _UNREADABLE:
        return None
    about = next((urljoin(home_url, h) for h, label in _ABOUT.findall(home or "")
                  if _ABOUT_WORDS.search(f"{label} {h}") and urlsplit(urljoin(home_url, h)).hostname == domain), None)
    pages = [home]
    if about:
        try:
            pages.append(fetch(about))
        except _UNREADABLE:
            pass
    text = strip_contacts(" ".join(_text(p) for p in pages if p))
    clean, _flags = sanitize_external(text)
    return clean[:SITE_CHARS] or None


def _sector_cv(session: Session, profile: Any, sector_text: str) -> Any:
    """CV adattato al settore dal Redattore (verifica di fedeltà inclusa) e generato in PDF."""
    from searchjob.cv.render import generate_cv
    from searchjob.cv.tailor import tailor_cv

    tailored = tailor_cv(session, profile, sector_text)
    return generate_cv(session, profile, "moderno", sheet=tailored.sheet, report=tailored.report, purpose="azienda")


def prepare_letter(session: Session, profile: Any, company: Company,
                   fetch: Callable[[str], str] | None = None) -> PreparedLetter:
    from searchjob.jobs.manual import fetch_page

    sheet = Sheet.model_validate(profile.sheet or {})
    site = site_extract(company.domain, fetch or (lambda url: fetch_page(url)))
    out = run_role("copywriter", {"profilo": sheet.model_dump(mode="json", exclude_none=True),
                                  "modello": sector_template(company.sector), "azienda": company.name or None,
                                  "sito": site}, profile_id=profile.id, session=session, skills=["spontanea"])
    paragraphs = [p for p in (_LEFTOVER.sub("", x).strip() for x in out.get("paragraphs") or []) if p]
    body = "\n\n".join(paragraphs)
    if not body or (violations := check_fidelity(sheet, body)):
        detail = "; ".join(v.detail for v in violations) if body else "lettera vuota"
        if body:
            agent_errors.record(session, "copywriter", "bozza_non_fedele",
                                "Lettera spontanea: " + agent_errors.describe(violations), profile_id=profile.id)
        return PreparedLetter("", None, False, f"Serve intervento: la lettera non supera la verifica ({detail})")
    sector = get_sector(company.sector or "")
    cv = _sector_cv(session, profile, f"Candidatura spontanea nel settore {sector.nome if sector else 'indicato'}. "
                                      f"{site or ''}")
    return PreparedLetter(f"{body}\n\n{FOOTER}", cv.pdf_document_id, True)
