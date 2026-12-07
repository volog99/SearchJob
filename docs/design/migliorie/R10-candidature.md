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
- **Immagini a 1366×768 e misura `pixelmatch`**: non fatte, memoria libera sotto 1,5 GB (1,1 GB). Il voto 9 sui tre assi non è misurato e non si dichiara raggiunto.
