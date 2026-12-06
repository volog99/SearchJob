# Migliorie rispetto al prototipo: R9c (Fonti e Collegamenti, prima parte)

Formato: pagina o funzione, com'era nel prototipo, cosa cambia, perché, prova.

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| Fonti, colonne | «Frequenza» e «Limite richieste» modificabili | una colonna «Quando legge» di sola lettura («Con la ricerca automatica», «Quando li aggiungi tu») e nessun limite | il backend ha una sola frequenza globale e nessun limite per fonte: un campo modificabile non avrebbe effetto | `fonti-tabella.test.ts` |
| Fonti, stato | Fatto / In corso / In coda / Errore / Spenta | anche «Serve la chiave», «Da reimparare», «Da configurare»; «In corso» non c'è | sono gli stati veri della fonte; il backend non dice quale fonte sta girando | `fonti-tabella.test.ts` |
| Fonti, ultima lettura | «ora · N annunci» | solo la data; manca il numero | `SourceOut` non dà il conteggio degli annunci per fonte e rigenerare il client avrebbe sbattuto contro #172 | `fonti-tabella-ui.test.tsx` |
| Fonti, errore | «Riprova adesso» e «Riprovo da solo alle HH:MM» | motivo vero dell'errore, «Reimpara» (siti imparati) e «Spegni la fonte» con «Annulla» | non esiste una rotta per rileggere una sola fonte né un orario di nuovo tentativo | `fonti-tabella-ui.test.tsx` |
| Fonti, cambio | toast «Salvato: voce prima → dopo» | toast con «Annulla» su ogni interruttore; l'interruttore cambia subito e torna com'era se il server rifiuta | stesso schema di R9b | `SourcesTable.tsx` |
| Lavoro da remoto | motivi dello scarto (C32/F58) | elenco, «accese N su M», «Mostra/Nascondi» | senza motivi veri nel backend non si scrivono | `fonti-tabella-ui.test.tsx` |
| Agenzie per il lavoro | riga con rinvio ad Aziende › Agenzie | nessuna riga: l'agenzia è una fonte come le altre | la pagina Agenzie non esiste ancora (R8b) | |
| Avvisi email | elenco con InfoJobs, Gi Group, SIISL | LinkedIn, Indeed, Subito, Jobrapido e le agenzie Randstad, Adecco, Gi Group, Manpower | elenco in `emailPortals.ts`, controllato contro `email_alert.SENDERS` (InfoJobs è in uscita dall'app) | `test_email_portals_list.py`, `fonti-avvisi-email.test.tsx` |
| Avvisi email, posta assente | passo 2 con indirizzo | «Prima collega la posta» con rinvio a Collegamenti | non si finge che funzioni | `fonti-avvisi-email.test.tsx` |
| Siti da imparare | sempre presente con campo indirizzo | compare solo se ci sono proposte vere; senza, non c'è nel DOM; niente campo «Controlla» | F56 non esiste | `fonti-tabella-ui.test.tsx` |
| Posta | «Verifica e collega» | resta «Salva account»; collegata mostra badge e server di invio e lettura; nota fissa in fondo | i test E2E e il pulsante di prima restano validi | `collegamenti-posta.test.tsx` |
| Connettori | Riprova, conferma di Scollega | conteggio «N collegati · M in errore», messaggio di vuoto, scheletro ed errore di rete; «Rimuovi» con conferma come prima | i comandi nuovi non hanno una rotta | `connectors.spec.ts` |

## Non fatto in R9c prima parte (con il motivo)

| Dove | Motivo |
| --- | --- |
| «Scollega» la posta, «Riprova» dei connettori in errore | manca la rotta di cancellazione dell'account email; richiede backend e client rigenerato, dopo #172 |
| «Quando una fonte non risponde», rinvii dei vecchi indirizzi, rinvio di Portali a Impostazioni › Candidature | toccano `settings/` e Impostazioni, che sono di R9b (#172): seconda parte |
| Colonna «Limite richieste», conteggio annunci per fonte, «Riprova adesso» per fonte | manca il backend |
| Immagini prima/dopo/prototipo | Ollama era acceso: nessuna prova col browser vero (errore J2-9) |
