# Errori del blocco fonti-mappa

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 710 | Codice nuovo di `jobs` che importava un file interno di `catalog` (`from searchjob.catalog import files`): cricchetto dei confini rosso in CI (PR #106), non eseguito in locale | Banale | fonti-mappa F2 | Un import tra moduli diversi dal proprio passa dall'`__init__` del modulo; prima del push di un file nuovo in `backend/searchjob/` si esegue anche `tests/test_boundaries.py` |
| 711 | Mappa: i punti venivano rifatti a ogni ridisegno della pagina (array `jobs` nuovo ogni volta) e il primo `fitBounds` animato partiva un fotogramma dopo: clic perso (`mappa.spec.ts` instabile in CI, PR #104), fuoco perso | Medio | fonti-mappa F3 | Un effetto che ricrea elementi cliccabili dipende da dati stabili (stessi elementi = stesso array); le viste imposte dal codice sulla mappa si danno con `animate: false` |
| 712 | Gruppi sulla mappa: test E2E scritto senza conoscere il comportamento di default della libreria (`spiderfyOnMaxZoom`: punti che non si separano prima dello zoom limite si aprono a ventaglio, che la scelta di un annuncio richiudeva); 6 E2E rossi in CI (PR #113) | Medio | fonti-mappa F3 | Per una libreria copiata si leggono le opzioni di default che toccano il percorso, e il clic si prova in happy-dom con le stesse opzioni dell app (`mappa-gruppi.test.ts`) |
