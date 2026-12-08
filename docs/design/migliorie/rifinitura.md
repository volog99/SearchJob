# Rifinitura: punti aperti dopo i voti dei critici

Restano solo le voci rinviate dalla chiusura di R10 (07/12/2026), con il motivo. Le altre sono chiuse: il dettaglio
è nei file delle tappe in questa cartella. Dove la funzione non c'è non ci sono pulsanti finti e nulla parte da solo.

| Voce | Perché rinviata |
| --- | --- |
| 23 mappe ATS per sistema e Zucchetti (F47) | la scheda riconosce il sistema dai link (`detect_ats`); una mappa dei campi per sistema, con prove reali e un test di contratto per ognuna, è una funzione nuova (fuori dal percorso di stabilità) |
| R9c «Riprova adesso», orario del prossimo tentativo, «Riprova dopo» | `run_search` gira per profilo: servono `source_id`, un lavoro in coda con esito e l'orario salvato |
| R9c «Frequenza» e «Limite richieste» per fonte | campi nuovi in `Source.config`, scheduler, giro di ricerca e controlli |
| R9b F50 «Molto grande» come ridisposizione (barra a icone, elenco sopra il dettaglio) | cambia barra laterale ed elenchi di tutte le pagine; oggi è uno zoom CSS (1,15 e 1,3), non provato dal vivo a 1366×768 |
| R6 contatori sulle schede del CV | il testo «Fedeltà ai fatti» non c'è nel prototipo: da chiudere come non richiesta se un critico lo conferma |
| R9d fuso orario (F58) | limite delle fonti: lo dà solo Himalayas (`timezoneRestrictions`) |
| Immagini a 1366×768 (R9b, R9c, R9d, R10) e confronto con `pixelmatch` | servono backend, Vite e Chromium insieme e il PC non aveva memoria: comandi in `docs/prove/ridisegno/R10.md` |
