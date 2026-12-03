# Adattato da career-ops/ats-vendor.mjs e dal riconoscimento del tenant in career-ops/providers/*.mjs
"""Riconosce la piattaforma di selezione (ATS) e il tenant dall'indirizzo della pagina carriere."""

import re
from urllib.parse import urlsplit

_NON_TENANT = {"www", "inrecruiting", "app", "api"}
# T11: pagine della piattaforma, non di un'azienda; piattaforme con l'azienda nel percorso o nel sottodominio.
_PLATFORM_PAGES = {"www", "app", "api", "j", "help", "support", "login", "signup"}
_BY_PATH = {"jobs.ashbyhq.com": "ashby", "apply.workable.com": "workable", "www.careers-page.com": "manatal",
            "careers-page.com": "manatal"}
_BY_SUBDOMAIN = {"recruitee.com": "recruitee", "teamtailor.com": "teamtailor", "breezy.hr": "breezy",
                 "bamboohr.com": "bamboohr", "pinpointhq.com": "pinpoint"}


def detect_ats(url: str | None) -> tuple[str, str] | None:
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    segments = [s for s in parts.path.split("/") if s]
    first = segments[0] if segments else ""
    if re.fullmatch(r"(?:job-boards|boards)(?:\.eu)?\.greenhouse\.io", host) and first:
        return "greenhouse", first.lower()
    if m := re.fullmatch(r"jobs\.(eu\.)?lever\.co", host):
        return ("lever", f"eu:{first}" if m.group(1) else first) if first else None
    if m := re.fullmatch(r"([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com", host):
        site = next((s for s in segments if not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", s)), "")
        return ("workday", f"{m.group(1)}.{m.group(2)}/{site}") if site else None
    if host in ("careers.smartrecruiters.com", "jobs.smartrecruiters.com") and first:
        return "smartrecruiters", first
    if re.fullmatch(r"[a-z0-9][a-z0-9-]*\.jobs\.personio\.(?:de|com)", host):
        return "personio", host
    if (m := re.fullmatch(r"([a-z0-9-]+)\.intervieweb\.it", host)) and m.group(1) not in _NON_TENANT:
        return "inrecruiting", m.group(1)
    return _detect_t11(host, first.lower())


def _detect_t11(host: str, first: str) -> tuple[str, str] | None:
    """Ashby, Workable e Manatal: `<host>/<azienda>`; le altre: `<azienda>.<dominio>`."""
    if host in _BY_PATH:
        ok = re.fullmatch(r"[a-z0-9][a-z0-9._-]*", first) and first not in _PLATFORM_PAGES
        return (_BY_PATH[host], first) if ok else None
    label, _, domain = host.partition(".")
    if domain in _BY_SUBDOMAIN and re.fullmatch(r"[a-z0-9][a-z0-9-]*", label) and label not in _PLATFORM_PAGES:
        return _BY_SUBDOMAIN[domain], label
    return None
