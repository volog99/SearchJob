"""Indeed (spec §5 «Dipendenti»): `/cmp/<nome>/reviews`, sempre col browser (scelta 2B). Il nome della scheda
si prova dal nome dell'azienda («Acme Finta» → `/cmp/Acme-Finta`); se la pagina non c'è, la ricerca delle aziende
del sito e solo la scheda il cui nome cita il soggetto."""

import re
from urllib.parse import quote, quote_plus, urljoin

from searchjob.inquiry.collectors.common import query_name
from searchjob.inquiry.collectors.pages import Outcome, SiteCollector, name_in
from searchjob.inquiry.types import Subject

BASE = "https://it.indeed.com"
_COMPANY = re.compile(r"href=[\"'](?:https://it\.indeed\.com)?/cmp/([A-Za-z0-9._~%-]+)[\"'/?]")


def _slug(name: str) -> str:
    return quote("-".join(name.replace("/", " ").split()), safe="-._~")


class IndeedCollector(SiteCollector):
    name, site, label = "indeed", "it.indeed.com", "Indeed"

    def start(self, subject: Subject) -> str | None:
        name = query_name(subject.name)
        return f"{BASE}/cmp/{_slug(name)}/reviews" if name else None

    def link(self, subject: Subject) -> str | None:
        name = query_name(subject.name)
        return f"{BASE}/companies/search?q={quote_plus(name)}" if name else None

    def follow(self, page: Outcome, subject: Subject) -> list[str]:
        if "/cmp/" in page.url and page.status == 404:  # scheda indovinata male: la ricerca delle aziende
            return [f"{BASE}/companies/search?q={quote_plus(query_name(subject.name))}"]
        if "/companies/search" in page.url:
            for slug in _COMPANY.findall(page.html):
                if name_in(slug, subject):
                    return [urljoin(BASE, f"/cmp/{slug}/reviews")]
        return []
