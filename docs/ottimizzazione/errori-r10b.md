# Errori di R10(b)

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`. Numero libero.

| # | Errore | Gravità | Fase/Task | Regola applicata |
| --- | --- | --- | --- | --- |
| 1 | Pagine spostate in linguette e componenti cancellati, ma il test che ne legge i sorgenti (`pagine-m7.test.tsx`) non è stato aggiornato: rosso solo in CI | Banale | R10(b) | Prima di spostare o cancellare un file: `grep -rn` del suo nome in `frontend/tests/`. Controllo: `frontend/tests/unit/pagine-m7.test.tsx` |
| 2 | Riga di modifica sotto la tabella con righe identificate per posizione: un utente nuovo in cima la ricreava e «Annulla» spariva (E2E rosso in CI) | Medio | R10(b) | `DataTable` con un `below` che ha uno stato passa `rowId`. Controllo: `frontend/tests/unit/admin-r10b-righe.test.tsx` |
| 3 | E2E nuovi instabili: «nessun evento» del monitor dopo «azzera», con il buffer del server riempito dagli altri file in parallelo; errore cercato in tutta la pagina, ripetuto anche dal toast | Banale | R10(b) | Negli E2E non si prova il vuoto di uno stato condiviso (va nel test unitario); un errore accanto al campo si cerca dentro il suo riquadro [scritta: dipende dal significato di cosa il test prova e dove cerca, nessuno schema lo riconosce senza falsi positivi] |
