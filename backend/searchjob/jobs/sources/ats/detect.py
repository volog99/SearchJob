# Adattato da career-ops/ats-vendor.mjs e dal riconoscimento del tenant in career-ops/providers/*.mjs
"""Riconosce la piattaforma di selezione (ATS) e il tenant dall'indirizzo della pagina carriere."""

import re
from urllib.parse import urlsplit

_NON_TENANT = {"www", "inrecruiting", "app", "api"}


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
    return None
