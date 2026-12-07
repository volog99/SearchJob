# Errori di R10(b)

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`. Numero libero.

| # | Errore | Gravità | Fase/Task | Regola applicata |
| --- | --- | --- | --- | --- |
| 1 | Pagine spostate in linguette e componenti cancellati, ma il test che ne legge i sorgenti (`pagine-m7.test.tsx`) non è stato aggiornato: rosso solo in CI | Banale | R10(b) | Prima di spostare o cancellare un file: `grep -rn` del suo nome in `frontend/tests/`. Controllo: `frontend/tests/unit/pagine-m7.test.tsx` |
