| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Un errore vero di «Leggi con l'AI» (`POST /documents/{id}/analyze`) entra nel registro con il nome «Carica documenti», perché in `actions.service.LABELS` il frammento `/documents` prende anche questa rotta. Non corretto in questa tappa | Banale | Difetti P5, D4 | Una rotta nuova di scrittura ha la sua voce in `LABELS`, prima di quella più generica [scritta: il difetto non è corretto in questa tappa e nessun controllo ancora confronta le rotte con le etichette] |
