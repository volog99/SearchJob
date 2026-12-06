# Migliorie rispetto al prototipo: R9c (Fonti e Collegamenti, prima parte)

Formato: pagina o funzione, com'era nel prototipo, cosa cambia, perché, prova.

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| Fonti, colonne | «Frequenza» e «Limite richieste» modificabili | una colonna «Quando legge» di sola lettura («Con la ricerca automatica», «Quando li aggiungi tu») e nessun limite | il backend ha una sola frequenza globale e nessun limite per fonte: un campo modificabile non avrebbe effetto | `fonti-tabella.test.ts` |
| Fonti, stato | Fatto / In corso / In coda / Errore / Spenta | anche «Serve la chiave», «Da reimparare», «Da configurare»; «In corso» non c'è | sono gli stati veri della fonte; il backend non dice quale fonte sta girando | `fonti-tabella.test.ts` |
| Fonti, ultima lettura | «ora · N annunci» | solo la data; «mai» diventa un trattino attenuato; manca il numero | `SourceOut` non dà il conteggio per fonte: va nella seconda parte, dopo #172, perché il client si rigenera lì | `fonti-tabella-ui.test.tsx` |
| Fonti, errore | «Riprova adesso» e «Riprovo da solo alle HH:MM» | motivo vero dell'errore, «Reimpara» (siti imparati) e «Spegni la fonte» con «Annulla» | non esiste una rotta per rileggere una sola fonte né un orario di nuovo tentativo | `fonti-tabella-ui.test.tsx` |
| Fonti, cambio | toast «Salvato: voce prima → dopo» | toast con «Annulla» solo dopo la risposta del server; «Annulla» rimette lo stato di prima; spegnere e riaccendere una fonte da sistemare la lascia da sistemare, con il suo motivo (`config.spenta_da` nel backend) | spegnere non ripara nulla | `fonti-interruttori.test.tsx`, `test_switch_off_and_on_keeps_what_needs_fixing` |
| Lavoro da remoto | motivi dello scarto (C32/F58) | elenco, «accese N su M», «Mostra/Nascondi» | senza motivi veri nel backend non si scrivono | `fonti-tabella-ui.test.tsx` |
| Agenzie per il lavoro | riga con rinvio ad Aziende › Agenzie | nessuna riga: l'agenzia è una fonte come le altre | la pagina Agenzie non esiste ancora (R8b) | |
| Avvisi email | elenco con InfoJobs, Gi Group, SIISL | LinkedIn, Indeed, Subito, Jobrapido e le agenzie Randstad, Adecco, Gi Group, Manpower | elenco in `emailPortals.ts`, controllato contro `email_alert.SENDERS` (InfoJobs è in uscita dall'app) | `test_email_portals_list.py`, `fonti-avvisi-email.test.tsx` |
| Avvisi email, posta assente | passo 2 con indirizzo | «Prima collega la posta» con rinvio a Collegamenti | non si finge che funzioni | `fonti-avvisi-email.test.tsx` |
| Siti da imparare | sempre presente con campo indirizzo | compare solo se ci sono proposte vere; senza, non c'è nel DOM; niente campo «Controlla» | F56 non esiste | `fonti-tabella-ui.test.tsx` |
| Posta | «Verifica e collega» | resta «Salva account» (salva soltanto: il nome non promette la verifica); badge «Salvata» finché «Verifica» non riesce, poi «Collegata» o «Non funziona»; «Invia prova» c'era già; guida in 2 passi senza posta (Gmail ha la sua guida in 3 passi con i link); «Impostazioni manuali» chiuse di serie, si aprono da sole solo per un servizio che il catalogo non conosce | il badge diceva «Collegata» anche senza verifica | `collegamenti-posta.test.tsx` |
| Connettori | Riprova, conferma di Scollega | riquadro con «N collegati · N da verificare · N in errore» nella testata e «N disponibili» accanto alla libreria; «Rimuovi» con conferma come prima | «da verificare» non è un errore | `collegamenti-connettori.test.tsx` |

## Non fatto in R9c prima parte (con il motivo)

| Dove | Motivo |
| --- | --- |
| «Scollega» la posta, «Riprova» dei connettori in errore | manca la rotta di cancellazione dell'account email; richiede backend e client rigenerato, dopo #172 |
| «Quando una fonte non risponde», rinvii dei vecchi indirizzi, rinvio di Portali a Impostazioni › Candidature | toccano `settings/` e Impostazioni, che sono di R9b (#172): seconda parte |
| Conteggio annunci per fonte, «Scollega» la posta | seconda parte di R9c, dopo #172 (client rigenerato lì) |
| «Riprova adesso», Frequenza e Limite per fonte | backend nuovo: in `rifinitura.md`, «R10 — da chiudere» |

## Primo giro di correzioni (06/12/2026: revisione e critico 6/6/6,5)

| Dove | Prima | Dopo |
| --- | --- | --- |
| Fonti, riga | nome ripetuto sotto il nome, «Elimina» rosso in una seconda riga, righe da 90 px | nome una volta e sotto solo ciò che il nome non dice (`descriptionOf`); «Elimina» nel menu «…» a fine riga; righe da 44 px |
| Fonti, testata | riepilogo in fondo, testata che scorre | «N attive su M» nella testata del riquadro; testata delle colonne fissa (la tabella scorre dentro il riquadro) |
| Fonti, errore | motivo e pulsanti su righe diverse | motivo a sinistra, azioni a destra sulla stessa riga; «Apri Collegamenti» anche per le fonti API in attesa della chiave |
| Lavoro da remoto | una fonte rotta restava nascosta nel gruppo chiuso | il gruppo si apre da solo e mostra «N da sistemare» |
| Avvisi email | «In coda» anche senza posta | «Da configurare» finché la posta non c'è; passi della guida con la cifra nel cerchio (`Steps`) |
| Dati grezzi | sparivano per le fonti non eliminabili | in modalità esperta per ogni fonte che li ha |
| Collegamenti | una colonna, tre larghezze diverse, connettori e plugin senza riquadro | due colonne: Posta e Claude Desktop a sinistra; Calendario e portali, Connettori, Plugin a destra; tutti in `Box` |
