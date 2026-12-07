# Errori di R10(b)

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`. Numero libero.

| # | Errore | Gravità | Fase/Task | Regola applicata |
| --- | --- | --- | --- | --- |
| 1 | Pagine spostate in linguette e componenti cancellati, ma il test che ne legge i sorgenti (`pagine-m7.test.tsx`) non è stato aggiornato: rosso solo in CI | Banale | R10(b) | Prima di spostare o cancellare un file: `grep -rn` del suo nome in `frontend/tests/`. Controllo: `frontend/tests/unit/pagine-m7.test.tsx` |
| 2 | Riga di modifica sotto la tabella con righe identificate per posizione: un utente nuovo in cima la ricreava e «Annulla» spariva (E2E rosso in CI) | Medio | R10(b) | `DataTable` con un `below` che ha uno stato passa `rowId`. Controllo: `frontend/tests/unit/admin-r10b-righe.test.tsx` |
