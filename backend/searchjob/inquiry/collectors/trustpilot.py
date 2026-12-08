"""Trustpilot (spec §5 «Clienti»): robots.txt con `Disallow: /` e 403 ai client non browser (verificato il 07/12),
quindi sempre col browser (scelta 2B). La scheda di un'azienda è `/review/<dominio>`: con il dominio si va lì
diretti; senza, la ricerca del sito e solo la scheda il cui dominio cita il nome (un omonimo non si apre)."""

import re
from urllib.parse import quote_plus, urljoin

from searchjob.inquiry.collectors.common import query_name
from searchjob.inquiry.collectors.pages import Outcome, SiteCollector, name_in
from searchjob.inquiry.types import Subject

BASE = "https://it.trustpilot.com"
_REVIEW_LINK = re.compile(r"href=[\"'](/review/[a-z0-9][a-z0-9.-]*\.[a-z]{2,})[\"'/?]", re.I)


def _domain(subject: Subject) -> str:
    return (subject.domain or "").strip().lower().removeprefix("www.").strip("/")


class TrustpilotCollector(SiteCollector):
    name, site, label = "trustpilot", "it.trustpilot.com", "Trustpilot"

    def start(self, subject: Subject) -> str | None:
        if domain := _domain(subject):
            return f"{BASE}/review/{quote_plus(domain)}"
        name = query_name(subject.name)
        return f"{BASE}/search?query={quote_plus(name)}" if name else None

    def about(self, subject: Subject) -> str:
        return _domain(subject) or super().about(subject)

    def follow(self, page: Outcome, subject: Subject) -> list[str]:
        if "/search" not in page.url:
            return []
        for path in _REVIEW_LINK.findall(page.html):
            if name_in(path.removeprefix("/review/").removeprefix("www.").rsplit(".", 1)[0], subject):
                return [urljoin(BASE, path)]
        return []
