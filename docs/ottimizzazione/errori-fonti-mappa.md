# Errori del blocco fonti-mappa

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 710 | Codice nuovo di `jobs` che importava un file interno di `catalog` (`from searchjob.catalog import files`): cricchetto dei confini rosso in CI (PR #106), non eseguito in locale | Banale | fonti-mappa F2 | Un import tra moduli diversi dal proprio passa dall'`__init__` del modulo; prima del push di un file nuovo in `backend/searchjob/` si esegue anche `tests/test_boundaries.py` |
| 711 | Mappa: i punti venivano rifatti a ogni ridisegno della pagina (array `jobs` nuovo ogni volta) e il primo `fitBounds` animato partiva un fotogramma dopo: clic perso (`mappa.spec.ts` instabile in CI, PR #104), fuoco perso | Medio | fonti-mappa F3 | Un effetto che ricrea elementi cliccabili dipende da dati stabili (stessi elementi = stesso array); le viste imposte dal codice sulla mappa si danno con `animate: false` |
