# Migliorie rispetto al prototipo: R8b (Candidature, Colloquio, Offerta)

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| «Candidati» | apre un invio | crea solo la bozza, avviso con link; l'invio resta a «Conferma» | nessun invio che l'utente non ha riletto | `candidatura-veloce.test.tsx`, test «nessun invio senza conferma» |
| Elenco, riga scelta | clic | anche frecce su/giù; l'indirizzo ricorda la scelta (`?app=`, `?filtro=`) | tastiera e link condivisibili | `candidature-r8b.spec.ts` |
| Colloquio, tipo | etichette | gruppo di scelta salvato, con «Scelto da me: …» e il motivo | non si indovina: si dice | `colloquio-offerta-r8b.test.tsx` |
| Colloquio, esito e note | – | «Bene / Così così / Male» + note, riga nel Registro | serve a ricordare com'è andata | `test_r8b.py` |
| Offerta, risposta | pulsante «Invia» | «Apri l'email pronta» (`mailto:`), nessun invio da SearchJob | l'app non scrive per te | `offerta-r8b.test.ts`, E2E |
| Offerta, mercato | frase fissa | calcolo su annunci veri (60 giorni, 30 km); con meno di 5 dice che non bastano | non inventa una statistica | `test_market.py` |
| «Aggiungi», nota | – | colonna `note` (migrazione 0107) | richiesta della lista | `test_r8b.py` |
| `/offerte` | pagina propria | rinvia alle Candidature se non c'è una scelta | un solo posto per le offerte | `candidature-r8b.spec.ts` |
