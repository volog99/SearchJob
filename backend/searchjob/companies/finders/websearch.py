"""Aziende dalla ricerca web («aziende <settore> <comune>») con il backend di ricerca esistente.
Elenchi e portali (Pagine Gialle, LinkedIn, aggregatori) non sono aziende: si scartano."""

import re

from searchjob.companies.models import CompanyCandidate
from searchjob.companies.sectors import Sector
from searchjob.jobs import websearch
from searchjob.jobs.webpolicy import host, never_read

DIRECTORIES = ("paginegialle.it", "paginebianche.it", "virgilio.it", "tripadvisor.", "facebook.com", "wikipedia.org",
               "infobel.", "cylex.", "kompass.", "europages.", "registroimprese.it", "ufficiocamerale.it",
               "reportaziende.it", "aziende.it", "atoka.", "infojobs.it", "subito.it")


def _name(title: str) -> str:
    return re.split(r"\s[-|–:·]\s", title)[0].strip()


def find(sectors: list[Sector], comune: str) -> list[CompanyCandidate]:
    backend = websearch.get_backend()
    out = []
    for sector in sectors:
        for r in backend.search(f"{sector.web} {comune}", max_results=10):
            domain = host(r.url)
            if not domain or never_read(r.url) or any(d in domain for d in DIRECTORIES):
                continue
            out.append(CompanyCandidate(name=_name(r.title) or domain, domain=domain, municipality=comune,
                                        sector=sector.key, found_by=["web"]))
    return out
