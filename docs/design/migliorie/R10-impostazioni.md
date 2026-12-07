# Migliorie rispetto al prototipo: R10 Impostazioni e flusso 8 «Da solo»

Formato: voce, com'era nel prototipo, cosa cambia, perché, prova. Le voci chiuse sono tolte da «R10 — da chiudere»
in `rifinitura.md`.

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| Flusso 8 «Da solo» (F20-F22) | invia da solo sopra il voto minimo, con 10 minuti per annullare | **prepara** da solo: dopo ogni ricerca riuscita, con l'interruttore acceso (spento di serie), prepara le anteprime delle migliori (voto minimo e tetto al giorno sono impostazioni) e avvisa «N candidature pronte da controllare». Ogni invio aspetta il «Conferma» sulla sua anteprima | decisione della regia: zero invii senza il tuo ok. Per questo «10 minuti per annullare» non serve: non parte nulla da annullare. Stesso percorso di «Candidatura veloce»: fedeltà di CV e lettera, pseudonimizzazione verso l'AI cloud, nessun documento d'identità allegato (se l'annuncio lo chiede la candidatura si ferma), tetto della spesa AI automatica | `test_auto_apply.py` (spento di serie, nessun invio, parte solo con la conferma, voto e tetto, profilo vuoto, documento d'identità, fedeltà e errore su un solo annuncio, accodamento dopo la ricerca); mutazione sull'interruttore e sul segno del tetto |
| Impostazioni › Candidature, testi | «Invia da solo», «Invii da solo al giorno», «Voto minimo per inviare da solo» | «Prepara da solo», «Candidature preparate al giorno (massimo)», «Voto minimo per prepararle da solo»; il testo dice che nessun invio parte | un testo non promette ciò che il codice non fa (errore R10i-1) | `impostazioni-r9b.test.tsx` |
| Sicurezza › Cassaforte | «Aperta dalle 9:12» | «Aperta dalle 09:12» (ora di Roma). Lo stato `/vault/status` dà `unlocked_at`, tenuto solo in memoria e azzerato dal blocco; riaprire una cassaforte già aperta non sposta l'ora | il backend non salvava l'ora dello sblocco | `test_vault.py`, `test_keytier.py`, `cassaforte-ora.test.tsx` |
| Sicurezza › Cassaforte, «Reimposta le chiavi» | pulsante con conferma | sempre presente per l'amministratore con la cassaforte creata; la conferma sta nella stessa riga («Sì, reimposta» / «Annulla») e dice che le chiavi si riaggiungono e che password e documenti non si toccano | prima compariva solo con il file delle chiavi illeggibile | `cassaforte-ora.test.tsx` |
| Generale › Formato delle date | per utente | salvato sull'utente (colonna `date_format`, migrazione 0114, `PATCH /users/me`) e adottato a ogni accesso; il browser tiene una copia per le pagine che leggono in modo sincrono. Un valore sconosciuto torna «numerico» | prima era per browser | `test_users.py::test_formato_date_per_utente`, `formato-date-utente.test.ts` |

## Non fatto

- F50 «Molto grande» come ridisposizione (barra a icone ed elenco sopra il dettaglio): cambia la barra laterale e le liste di
  tutte le pagine, fuori dal perimetro di questa PR e da provare dal vivo; resta in «R10 — da chiudere».
- Immagini «dopo» di Impostazioni: le fa R10(b).
