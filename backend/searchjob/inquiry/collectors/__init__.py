"""Raccoglitori dell'indagine (spec §4.1, §5). Aggiungerne uno = una classe piccola in questa cartella + una riga in
`COLLECTORS` + il test di contratto (`tests/inquiry/test_collector_contract.py`, parametrico su questo elenco).

Regole del contratto: niente rete fuori da `ctx` (motori, `client`, `browser`); rispetta `ctx.deadline`; estratti
≤ 400 caratteri; mai eccezioni fuori dal raccoglitore (un errore diventa `SourceStatus("errore")`); un blocco diventa
`SourceStatus("bloccata")` e il sito va in `ctx.blocked`, senza un secondo tentativo; le prove escono con
`match="incerta"` (la decide `relevance.apply`), tranne i segnali locali dell'annuncio (`certa`). Per la persona si
usa solo `ctx.search_person`. Le righe di N1 (motori, persona, Reddit, GDELT, HN, segnali locali) arrivano per prime;
N2 aggiunge le sue dopo l'unione di N1."""

from searchjob.inquiry.types import Collector

COLLECTORS: list[Collector] = []
