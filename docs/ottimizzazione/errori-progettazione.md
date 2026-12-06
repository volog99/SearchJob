# Errori della progettazione (Carlo)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 792 | Stato di un lavoro dichiarato al capo (06/12/2026) letto da una riga vecchia di AGENTS.md: le tappe T6–T17 risultavano «sospese» e valevano giorni di lavoro, mentre erano unite dal 03/12 (PR #17–#33) | Medio | Progettazione (Carlo) | Prima di dichiarare lo stato di un lavoro si legge `docs/roadmap.md` o `gh pr list`, mai solo AGENTS.md [scritta: nessun controllo automatico; regola di processo] |
| 793 | Comando per il capo con un percorso Windows senza virgolette in Git Bash (06/12/2026): le barre rovesciate sono state cancellate e il file `.env` è risultato sbagliato | Medio | Progettazione (Carlo) | Ogni percorso Windows in un comando per il capo va tra virgolette singole, es. `'C:/Users/utente/Desktop/SearchJob/.env'` [scritta: nessun controllo automatico; regola di scrittura dei comandi] |
