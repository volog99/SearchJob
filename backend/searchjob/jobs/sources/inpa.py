"""Adattatore `inpa`: bandi del Portale inPA (spec Fonti pubbliche §2.1).

Sitemap pubblica dei bandi (indicata da robots.txt) → nuovi `concorso_id` → pagina del bando, già completa
in HTML con etichette fisse: niente Playwright e niente `/wp-json/` (vietato da robots). Il titolo di studio
sta nel PDF allegato, su un dominio che robots.txt chiude: senza PDF il requisito resta «? da verificare»."""

import html as htmlmod
import io
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx

from searchjob.jobs.manual import fetch_page, fetch_response
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import RawJob, SearchQuery, expand_roles, matches_roles

SITEMAP = "https://www.inpa.gov.it/sitemap-bandi.xml"
MAX_DETAILS = 120  # pagine di bando per giro: ~105 bandi nuovi al giorno, gli arretrati al giro dopo
FIRST_RUN_DAYS = 7  # finestra dei bandi considerati (dal più recente della sitemap): mai l'archivio
KEEP_SEEN = 5_000
UNREADABLE = "Bando su inPA: dettagli sul sito inPA."
_URL = re.compile(r"<url>\s*<loc>([^<]+concorso_id=(\w+))</loc>\s*(?:<lastmod>([^<]+)</lastmod>)?", re.S)
_LABEL = re.compile(r'<span class="concorso-label[^"]*">\s*([^<:]+):?\s*</span>\s*'
                    r'(?:</p>\s*<p[^>]*>)?\s*<span class="concorso-content[^"]*">(.*?)</span>', re.S)
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
_MEDIA = re.compile(r'href="(https://portale\.inpa\.gov\.it/api/media/[0-9a-f-]+)"')
_STUDY = re.compile(r"(licenza (?:media|di scuola secondaria di primo grado)|diploma[^.;\n]{0,80}|"
                    r"laurea (?:triennale|magistrale|specialistica)[^.;\n]{0,60}|laurea[^.;\n]{0,60})", re.I)
MONTHS = {m: i for i, m in enumerate(["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
                                      "agosto", "settembre", "ottobre", "novembre", "dicembre"], start=1)}


def it_date(text: str | None) -> str | None:
    """«09 Novembre 2026 00:01» o «6 dicembre 2026» → «2026-11-09»."""
    m = re.search(r"(\d{1,2})\s+([a-zA-Zàé]+)\s+(\d{4})", text or "")
    if not m or m.group(2).lower() not in MONTHS:
        return None
    return f"{m.group(3)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def parse_bando(page: str) -> dict[str, Any]:
    fields = {_text(k): _text(v) for k, v in _LABEL.findall(page)}
    title = _H1.search(page)
    return {"title": _text(title.group(1)) if title else None, "fields": fields, "media": _MEDIA.findall(page)}


def _study_title(urls: list[str], client: httpx.Client, robots: dict) -> str | None:
    """Titolo di studio dal PDF del bando, solo se robots.txt lo consente."""
    from pypdf import PdfReader

    for url in urls[:2]:
        try:
            data = fetch_response(url, client, robots).content
            reader = PdfReader(io.BytesIO(data))
            text = " ".join((p.extract_text() or "") for p in reader.pages[:6])
        except Exception:  # noqa: BLE001 - robots che vieta, rete o PDF illeggibile: requisito da verificare
            continue
        if m := _STUDY.search(text):
            return re.sub(r"\s+", " ", m.group(1)).strip()
    return None


def _new_ids(sitemap: str, seen: set[str]) -> list[tuple[str, str]]:
    entries = [(url.replace("&amp;", "&"), cid, lastmod or "") for url, cid, lastmod in _URL.findall(sitemap)]
    fresh = [e for e in entries if e[1] not in seen]
    newest = max((e[2][:10] for e in entries if e[2]), default="")
    if newest:  # solo i bandi dell'ultima settimana, non l'archivio (anche dopo la prima lettura)
        since = (date.fromisoformat(newest) - timedelta(days=FIRST_RUN_DAYS)).isoformat()
        fresh = [e for e in fresh if e[2][:10] >= since]
    fresh.sort(key=lambda e: e[2], reverse=True)
    return [(url, cid) for url, cid, _ in fresh[:MAX_DETAILS]]


def _job(url: str, cid: str, page: str | None, client: httpx.Client, robots: dict) -> RawJob:
    now = datetime.now(UTC)
    if not page:
        return RawJob(source_kind="inpa", external_id=cid, fetched_at=now, url=url, title=f"Bando inPA {cid[:8]}",
                      description=UNREADABLE)
    data = parse_bando(page)
    f = data["fields"]
    study = _study_title(data["media"], client, robots)
    requirement = f"Titolo di studio: {study}" if study else "Titolo di studio: ? da verificare (nel bando PDF)"
    return RawJob(source_kind="inpa", external_id=cid, fetched_at=now, url=url,
                  title=data["title"] or f"Bando inPA {cid[:8]}", company=f.get("Ente di riferimento"),
                  location=f.get("Area geografica"), description=f.get("Descrizione") or UNREADABLE,
                  posted_at=it_date(f.get("Data apertura candidature")),
                  expires_at=it_date(f.get("Data chiusura candidature")), requirements=[requirement],
                  apply_channel="portale", apply_url=url,
                  raw={"posti": f.get("Numero di posti"), "valutazione": f.get("Valutazione"),
                       "allegati": data["media"]})


class InpaAdapter:
    kind = "inpa"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        robots: dict = {}
        seen = list(source.config.get("visti") or [])
        sitemap = fetch_response(SITEMAP, client, robots).text  # per intero: resta il tetto di 10 MB
        todo = _new_ids(sitemap, set(seen))
        roles = expand_roles(query.roles)
        jobs: list[RawJob] = []
        for url, cid in todo:
            try:
                page = fetch_page(url, client, robots)
            except (httpx.HTTPError, PermissionError):
                page = None  # titolo e link, il resto sul sito inPA
            job = _job(url, cid, page, client, robots)
            if not page or matches_roles(f"{job.title} {job.description}", roles):
                jobs.append(job)
            seen.append(cid)
        source.config = {**source.config, "visti": seen[-KEEP_SEEN:]}
        return jobs
