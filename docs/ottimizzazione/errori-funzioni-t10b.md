# Errori di T10b «Andamento»

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| FT10b-1 | Due schemi dell'API con lo stesso nome (`Funnel`, `Comparison`) di schemi esistenti: il client rigenerato rinomina quelli vecchi e il frontend non compila | Banale | Funzioni T10b | Gli schemi nuovi dell'API hanno il prefisso della funzione; controllo `scripts/prepr.sh` (client rigenerato e `tsc`) |
| FT10b-2 | Tempo attivo mandato con axios (XHR) anche alla chiusura della scheda: la richiesta si interrompeva | Medio | Funzioni T10a (revisione) | Ciò che parte alla chiusura usa `fetch` con `keepalive`; test `frontend/tests/unit/tempo-attivo.test.tsx` |
