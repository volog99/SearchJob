# R10 Candidature: voci chiuse e rimaste (07/12/2026)

Pagina Candidature (`/candidature`, dettaglio `ApplicationPane`). Ogni voce chiusa è tolta da `rifinitura.md`.

## Chiuse

| Voce | Cosa è stato fatto | Perché così |
| --- | --- | --- |
| R9c2-1 privacy, audit «candidatura_email» | `deliver_email` salva «Amministratore» al posto di un indirizzo email (come `connector_setup.py`); prova `test_audit_candidatura_email_senza_indirizzo_email` | l'email dell'utente non resta nel database; il punto unico copre anche la rotta, l'MCP e l'assistente, che passano `user.email` |
| 9 (F24) «Inviata (segnata da te)» che si chiude con l'email | `mail/replies.py::_confirm_outside`: la prima risposta vera dell'azienda aggiunge l'evento `conferma_da_posta` (una volta sola); il dettaglio scrive «Confermata dalla posta il …», oppure «Si chiude da sola quando la posta trova la risposta dell'azienda». Prove: due test in `test_replies.py` (con falso positivo: le candidature inviate da SearchJob non lo ricevono) e mutazione verificata | usa l'abbinamento per dominio o nome azienda che c'era già; lo stato non cambia mai (resta «Inviata») e non serve un campo nuovo |
| F26 copia dell'annuncio nella pagina | rotta `GET /applications/{id}/posting` e riquadro «Copia dell'annuncio» (testo, requisiti, «Copia il testo», data); senza testo lo dice e offre il link | il testo è quello salvato nell'annuncio locale di SearchJob |
| «Chi conosco qui» | nel dettaglio compare il riquadro già usato negli annunci (`KnownContacts`): contatti della rubrica nella stessa azienda, con «Chiedi una segnalazione»; senza contatti non compare | stesso componente e stessa rotta, nessun dato nuovo |

## Rimaste

- **8 «Da solo» (F20-F22)**: non fatto. Serve un motore degli invii in coda (3 al giorno, voto minimo, 10 minuti per annullare) con il test «zero invii senza ok» e l'interruttore in Impostazioni, che qui non si tocca. Resta spento; nessun pulsante finto.
- **Import del CSV LinkedIn** per «Chi conosco qui» (pagina Contatti).
- **Copia dell'annuncio congelata (PDF)**: oggi è il testo dell'annuncio locale con la data della candidatura; se l'annuncio viene riletto il testo può cambiare. Per congelarlo serve una colonna nuova (migrazione).
- **Immagini a 1366×768 e misura `pixelmatch`**: non fatte. La memoria libera era 1,7 GB, ma servono database, API, Vite e Chromium insieme (oltre 1 GB) e il PC deve restare libero; le prove di layout sono nei test E2E (`candidature-r10.spec.ts`, viewport 1366×768). Il voto 9 sui tre assi non è misurato e non si dichiara raggiunto.
- **Scheda dell'azienda**: nell'app non esiste una pagina per singola azienda; «Azienda» apre l'annuncio, che la descrive. Una scheda vera è un lavoro a parte.
- **CV della candidatura**: il CV inviato non ha una pagina propria (gli allegati sono nomi di file). Per le bozze «Apri il CV» apre l'anteprima, che mostra il CV di quella candidatura; per le inviate resta solo il nome del file.
- **«L'ho inviata / Ho premuto Invia»** del prototipo per «Da inviare»: non esiste nel flusso attuale (l'invio passa da «Controlla e invia» e «Conferma invio»); non fatto.

## Giro 1 delle correzioni (07/12/2026)

| Punto | Correzione |
| --- | --- |
| Revisione 1 | guardie in `scripts/mutazioni.py` per l'audit «Amministratore» e per `_confirm_outside` (una sola conferma dalla posta) |
| Revisione 2 | `quick_apply.py`: l'audit scrive sempre «Amministratore», mai l'email né un testo libero |
| Revisione 3 | scelta dichiarata in `replies.py`: anche un rifiuto è una risposta vera e conferma la ricezione |
| Critico 1 | «Correggi e invia» c'è solo se la bozza esiste (prova E2E, anche senza bozza), la copia negli appunti controlla l'esito e mostra l'errore |
| Critico 2 | «Rivedi il sollecito» è l'azione primaria in testata per «inviata» con bozza; la scheda del sollecito sta subito sotto la testata |
| Critico 3 | «Azienda» apre l'annuncio, «Contatto» apre la rubrica se il destinatario è un contatto noto; «Apri il CV» apre l'anteprima della candidatura |
| Critico 4 | stato, report del CV, note e colloquio in un riquadro «Gestisci la candidatura», ripiegato (aperto per le bozze), subito sotto i dati; titoli coerenti, niente sfondo diverso |
| Critico 5 | colonne della tabella 124/180/72/96 come nel prototipo |
