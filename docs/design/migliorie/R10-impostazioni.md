# Migliorie rispetto al prototipo: R10 Impostazioni e flusso 8 «Da solo»

Formato: voce, com'era nel prototipo, cosa cambia, perché, prova. Le voci chiuse sono tolte da «R10 — da chiudere»
in `rifinitura.md`.

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| Flusso 8 «Da solo» (F20-F22) | invia da solo sopra il voto minimo, con 10 minuti per annullare | **invio diretto** (decisione del capo del 07/12/2026, nessuna finestra per annullare): con l'interruttore acceso (spento di serie, «Invia senza chiedere») dopo ogni ricerca riuscita il motore prepara e invia subito le migliori, fino al tetto del giorno (valori di serie 8 e 2, obbligatori: l'interruttore non si accende senza). Stesso percorso di «Candidatura veloce»: fedeltà di CV e lettera, pseudonimizzazione verso l'AI cloud, tetto della spesa AI. Se la fedeltà non passa, manca un dato, c'è un sospetto di truffa o servirebbe un documento d'identità, nulla parte: la candidatura resta in «Conferma» con il motivo e arriva una notifica. I documenti d'identità non si allegano MAI. Ogni invio è nel registro con l'ora e in una notifica | la regia aveva scritto «zero invii senza ok» in contrasto con la spec (errore R10i-3); il capo ha deciso l'invio diretto il 07/12/2026 | `test_auto_apply.py` (spento di serie, invio subito con registro e notifica, voto e tetto, tetto con passate concorrenti, tetto della spesa AI, voto/tetto mancanti, profilo vuoto, documento d'identità richiesto e mai allegato, truffa, fedeltà, invio che non parte, errore su un solo annuncio, accodamento); `test_app_settings.py` (voto e tetto non vuoti); mutazioni in `scripts/mutazioni.py` su interruttore, tetto della spesa AI, truffa e documenti d'identità |
| Impostazioni › Candidature, testi | «Invia da solo», «Invii da solo al giorno», «Voto minimo per inviare da solo» | «Invia senza chiedere» (spiega cosa invia, voto minimo, tetto, niente documenti d'identità), «Candidature inviate al giorno (massimo)», «Voto minimo per inviarle da solo»; voto e tetto obbligatori, interruttore bloccato con la spiegazione se mancano | il testo dice cosa fa il codice, né più né meno (errore R10i-1) | `da-solo-impostazioni.test.ts` |
| Sicurezza › Cassaforte | «Aperta dalle 9:12» | «Aperta dalle 09:12» (ora di Roma). Lo stato `/vault/status` dà `unlocked_at`, tenuto solo in memoria e azzerato dal blocco; riaprire una cassaforte già aperta non sposta l'ora | il backend non salvava l'ora dello sblocco | `test_vault.py`, `test_keytier.py`, `cassaforte-ora.test.tsx` |
| Sicurezza › Cassaforte, «Reimposta le chiavi» | pulsante con conferma | sempre presente per l'amministratore con la cassaforte creata; la conferma sta nella stessa riga («Sì, reimposta» / «Annulla») e dice che le chiavi si riaggiungono e che password e documenti non si toccano | prima compariva solo con il file delle chiavi illeggibile | `cassaforte-ora.test.tsx` |
| Generale › Formato delle date | per utente | salvato sull'utente (colonna `date_format`, migrazione 0114, `PATCH /users/me`) e adottato a ogni accesso; il browser tiene una copia per le pagine che leggono in modo sincrono. Un valore sconosciuto torna «numerico» | prima era per browser | `test_users.py::test_formato_date_per_utente`, `formato-date-utente.test.ts` |

## Non fatto

- F50 «Molto grande» come ridisposizione (barra a icone ed elenco sopra il dettaglio): cambia la barra laterale e le liste di
  tutte le pagine, fuori dal perimetro di questa PR e da provare dal vivo; resta in «R10 — da chiudere».
- Immagini «dopo» di Impostazioni: le fa R10(b).
