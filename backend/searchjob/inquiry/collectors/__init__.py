"""Raccoglitori dell'indagine (spec §4.1, §5). Aggiungerne uno = una classe piccola in questa cartella + una riga in
`COLLECTORS` + il test di contratto (`tests/inquiry/test_collector_contract.py`, parametrico su questo elenco).

Regole del contratto: niente rete fuori da `ctx` (motori, `client`, `browser`); rispetta `ctx.deadline`; estratti
≤ 400 caratteri; mai eccezioni fuori dal raccoglitore (un errore diventa `SourceStatus("errore")`); un blocco diventa
`SourceStatus("bloccata")` e il sito va in `ctx.blocked`, senza un secondo tentativo; le prove escono con
`match="incerta"` (la decide `relevance.apply`), tranne i segnali locali dell'annuncio (`certa`). Per la persona si
usa solo `ctx.search_person`. Le righe di N1 (motori, persona, Reddit, GDELT, HN) arrivano per prime; N2 aggiunge le
sue dopo l'unione di N1. I segnali locali dell'annuncio non sono qui: sono dell'annuncio, non del soggetto
(`local.local_evidence`)."""

from searchjob.inquiry.collectors.glassdoor import GlassdoorCollector
from searchjob.inquiry.collectors.hn import HnCollector
from searchjob.inquiry.collectors.indeed import IndeedCollector
from searchjob.inquiry.collectors.news import NewsCollector
from searchjob.inquiry.collectors.official import OfficialCollector
from searchjob.inquiry.collectors.person import PersonCollector
from searchjob.inquiry.collectors.places import PlacesCollector
from searchjob.inquiry.collectors.reddit import RedditCollector
from searchjob.inquiry.collectors.search import SearchCollector
from searchjob.inquiry.collectors.trustpilot import TrustpilotCollector
from searchjob.inquiry.types import Collector

COLLECTORS: list[Collector] = [SearchCollector(), PersonCollector(), RedditCollector(), NewsCollector(), HnCollector(),
                               # N2: pagine dirette col browser (scelta 2B), Places, dati ufficiali
                               TrustpilotCollector(), GlassdoorCollector(), IndeedCollector(), PlacesCollector(),
                               OfficialCollector()]
