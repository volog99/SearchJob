# Errori di T10a «Andamento»

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| FT10a-1 | Un file di interfaccia «nuovo» (`affinity/service.py`) scritto con Write senza controllare che esistesse: sovrascritto il modulo dell'affinità. Preso dal primo test (import fallito) e ripristinato da git | Banale | Funzioni T10a | Prima di creare un file si elenca la cartella; un file di interfaccia esistente si estende con Edit [scritta: la scelta di scrivere un file nuovo non si controlla da codice] |
