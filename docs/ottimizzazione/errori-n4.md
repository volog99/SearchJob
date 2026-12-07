| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Finestra dell'indagine: per un annuncio mai indagato l'API risponde `null` ma il client generato lo trasforma in `{}`, quindi il primo clic non chiedeva nulla e mostrava «Aggiorna» ed «Elimina indagine». L'E2E che lo vede non era mai stato eseguito prima della PR | Grave | Indagine N4 | Una lettura che può rispondere `null` si controlla su un campo obbligatorio (`r.data?.status`), non con `??`; il caso «nessun dato» ha il suo E2E con risposta `null` (controllo: `frontend/tests/indagine.spec.ts`) |
