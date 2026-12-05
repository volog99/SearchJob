# Errori del blocco fonti-mappa

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 713 | Mappa: i punti venivano rifatti a ogni ridisegno della pagina (array `jobs` nuovo ogni volta) e il primo `fitBounds` animato partiva un fotogramma dopo: clic perso (`mappa.spec.ts` instabile in CI, PR #104), fuoco perso | Medio | fonti-mappa F3 | Un effetto che ricrea elementi cliccabili dipende da dati stabili (stessi elementi = stesso array, provato da `frontend/tests/unit/mappa-annunci.test.ts`); le viste imposte dal codice sulla mappa si danno con `animate: false` |
| 714 | Gruppi sulla mappa: test E2E scritto senza conoscere il comportamento di default della libreria (`spiderfyOnMaxZoom`: punti che non si separano prima dello zoom limite si aprono a ventaglio, che la scelta di un annuncio richiudeva); 6 E2E rossi in CI (PR #113) | Medio | fonti-mappa F3 | Per una libreria copiata si leggono le opzioni di default che toccano il percorso, e il clic si prova in happy-dom con le stesse opzioni dell'app (`frontend/tests/unit/mappa-gruppi.test.ts`) |
