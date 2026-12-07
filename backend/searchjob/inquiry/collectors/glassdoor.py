"""Glassdoor (spec §5 «Dipendenti»): sempre col browser (scelta 2B). L'indirizzo delle recensioni contiene un
numero interno dell'azienda, quindi prima la ricerca del sito, poi solo la scheda il cui nome cita il soggetto.
Glassdoor blocca spesso: allora passa al capo (`handoff.py`); il rendimento vero si prova in N4."""

import re
from urllib.parse import quote_plus, urljoin

from searchjob.inquiry.collectors.common import query_name
from searchjob.inquiry.collectors.pages import Outcome, SiteCollector, name_in
from searchjob.inquiry.types import Subject

BASE = "https://www.glassdoor.it"
_REVIEWS = re.compile(r"href=[\"']((?:https://www\.glassdoor\.it)?/Recensioni/([^\"'?#]+?)-Recensioni-E(\d+)"
                      r"(?:_P\d+)?\.htm)", re.I)
_OVERVIEW = re.compile(r"href=[\"'](?:https://www\.glassdoor\.it)?/Panoramica/Lavorare-presso-([^\"'?#]+?)"
                       r"-EI_IE(\d+)\.", re.I)


class GlassdoorCollector(SiteCollector):
    name, site, label = "glassdoor", "glassdoor.it", "Glassdoor"

    def start(self, subject: Subject) -> str | None:
        name = query_name(subject.name)
        return f"{BASE}/Search/results.htm?keyword={quote_plus(name)}" if name else None

    def follow(self, page: Outcome, subject: Subject) -> list[str]:
        if "/Search/" not in page.url:
            return []
        for _href, slug, number in _REVIEWS.findall(page.html):
            if name_in(slug, subject):
                return [urljoin(BASE, f"/Recensioni/{slug}-Recensioni-E{number}.htm")]
        for slug, number in _OVERVIEW.findall(page.html):
            if name_in(slug, subject):
                return [urljoin(BASE, f"/Recensioni/{slug}-Recensioni-E{number}.htm")]
        return []
