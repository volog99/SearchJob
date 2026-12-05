# Adattato da career-ops/ats-vendor.mjs e dal riconoscimento del tenant in career-ops/providers/*.mjs
# (MIT, © 2026 Santiago Fernández de Valderrama, commit d13fbc1; domini di Factorial da providers/factorial.mjs).
# Impronte dei widget (spec js-formati §5): domini e configurazioni dei fornitori riscritti da noi e verificati sui
# loro script il 05/12/2026 (Greenhouse `embed/job_board/js`, Workable `assets/embed.js`, SmartRecruiters
# `smart_widget.js`); l'elenco di webappanalyzer (GPL-3.0) è servito solo come idea, regola (b) di AGENTS.md.
"""Riconosce la piattaforma di selezione (ATS) e il tenant dall'indirizzo della pagina carriere o dai widget che la
pagina incorpora (`iframe[src]`, `script[src]`, configurazione del widget)."""

import html as htmllib
import re
from urllib.parse import parse_qs, urljoin, urlsplit

_NON_TENANT = {"www", "inrecruiting", "app", "api"}
# T11: pagine della piattaforma, non di un'azienda; piattaforme con l'azienda nel percorso o nel sottodominio.
_PLATFORM_PAGES = {"www", "app", "api", "j", "help", "support", "login", "signup"}
_BY_PATH = {"jobs.ashbyhq.com": "ashby", "apply.workable.com": "workable", "www.careers-page.com": "manatal",
            "careers-page.com": "manatal"}
_BY_SUBDOMAIN = {"recruitee.com": "recruitee", "teamtailor.com": "teamtailor", "breezy.hr": "breezy",
                 "bamboohr.com": "bamboohr", "pinpointhq.com": "pinpoint"}
# Domini di Factorial (elenco esplicito: `acme.factorialhr.com.evil.example` non è un tenant). `factorialhr.com`
# reindirizza: la bacheca si legge su `<tenant>.factorial.com`, come fa career-ops.
FACTORIAL_DOMAINS = (
    "factorial.ae", "factorial.be", "factorial.ch", "factorial.co", "factorial.com", "factorial.es", "factorial.fr",
    "factorial.it", "factorial.ke", "factorial.mx", "factorial.pl", "factorial.rs", "factorialhr.ar",
    "factorialhr.cl", "factorialhr.co", "factorialhr.co.uk", "factorialhr.com", "factorialhr.com.ar",
    "factorialhr.com.br", "factorialhr.com.de", "factorialhr.de", "factorialhr.pt")
_FACTORIAL_NOT_BOARD = {"www", "app", "api", "help", "blog"}
_LABEL = re.compile(r"[a-z0-9][a-z0-9-]*")
_TOKEN = re.compile(r"[A-Za-z0-9_-]+")
_SRC = re.compile(r"<(?:iframe|script)\b[^>]*?\s(?:data-)?src\s*=\s*[\"']([^\"']+)[\"']", re.I)
_WORKABLE_JS = re.compile(r"\bsrc\s*=\s*[\"']https://(?:www\.)?workable\.com/assets/embed\.js", re.I)
_WORKABLE_ID = re.compile(r"\bwhr_embed\(\s*[\"']?([a-z0-9][a-z0-9._-]*)[\"']?\s*,", re.I)
_SMART_JS = re.compile(r"\bsrc\s*=\s*[\"']https://static\.smartrecruiters\.com/job-widget/", re.I)
_SMART_CODE = re.compile(r"[\"']company_code[\"']\s*:\s*[\"']([A-Za-z0-9_-]+)[\"']")


def factorial_host(host: str) -> str | None:
    """`<tenant>.<dominio di Factorial>` da leggere, o None se l'host non è una bacheca di Factorial."""
    for domain in FACTORIAL_DOMAINS:
        tenant = host.removesuffix("." + domain)
        if tenant != host:
            if not _LABEL.fullmatch(tenant) or tenant in _FACTORIAL_NOT_BOARD:
                return None
            return f"{tenant}.{'factorial.com' if domain == 'factorialhr.com' else domain}"
    return None


def detect_ats(url: str | None) -> tuple[str, str] | None:
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    segments = [s for s in parts.path.split("/") if s]
    first = segments[0] if segments else ""
    if re.fullmatch(r"(?:job-boards|boards)(?:\.eu)?\.greenhouse\.io", host) and first:
        if first == "embed":  # widget: il token è in `for=` (`/embed/job_board/js?for=<token>`)
            token = (parse_qs(parts.query).get("for") or [""])[0]
            return ("greenhouse", token.lower()) if _TOKEN.fullmatch(token) else None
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
    if host == "join.com" and first == "companies" and len(segments) > 1:
        return ("join", segments[1]) if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", segments[1]) else None
    if found := factorial_host(host):
        return "factorial", found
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


def embedded_ats(html: str, base: str) -> tuple[str, str, str] | None:
    """(piattaforma, tenant, indirizzo) del primo widget ATS della pagina: iframe e script con l'indirizzo della
    bacheca, o la configurazione del widget di Workable e SmartRecruiters accanto al loro script. L'indirizzo
    restituito è riconosciuto da `detect_ats`: si salva con la fonte come gli altri."""
    for src in _SRC.findall(html or ""):
        try:
            url = urljoin(base, htmllib.unescape(src).strip())
            found = detect_ats(url)
        except ValueError:
            continue  # indirizzo scritto male nella pagina: si salta
        if found:
            return (*found, url)
    if _WORKABLE_JS.search(html or "") and (m := _WORKABLE_ID.search(html)):
        tenant = m.group(1).lower()
        return "workable", tenant, f"https://apply.workable.com/{tenant}/"
    if _SMART_JS.search(html or "") and (m := _SMART_CODE.search(html)):
        return "smartrecruiters", m.group(1), f"https://careers.smartrecruiters.com/{m.group(1)}"
    return None
