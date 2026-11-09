# Fase 6 — decisioni prese e problemi minori rinviati

Estratto dal registro di avanzamento della Fase 6, cancellato a fine fase. Ogni decisione indica anche il costo se si rivela sbagliata.

## Decisioni prese durante le task
- Ruling: Contact ha profile_id (spec non lo elenca) — tutti i dati sono per profilo — costo: nessuno.
- Ruling: contatti delle aziende senza scadenza — CT §3 la prevede solo per gli annunci — costo: rubrica più lunga.
- Ruling: scadenza tolta in modo pigro dalla pulizia (candidatura o email_ricevuta) — niente aggancio a ogni creazione di candidatura — costo: per al massimo un giorno il contatto mostra ancora la scadenza.
- Ruling: referente + una sola email/telefono nello stesso annuncio = un contatto; nome da solo e form non sono contatti — CT §4 richiede email o telefono — costo: referenti senza recapito non in rubrica.
- Ruling: NoteLink senza FK (destinazione polimorfa); orfani scartati in lettura e cancellati dalla pulizia — costo: righe orfane fino alla pulizia.
- Ruling: stato del collegamento ok/modificato/rimosso con SequenceMatcher ≥ 0,5 vicino all'anchor — costo: modifiche piccole classificate «rimosso» se il testo si sposta molto.
- Task 2: Ruling: un referente con al più un'email e un telefono = un contatto (estende «una sola email o un solo telefono» del piano) — l'annuncio tipico ha nome, telefono ed email insieme — costo: due referenti diversi con un recapito ciascuno restano separati
- Task 2: Ruling: aggancio in save_contacts e company_contacts (non in search.py) e save_contacts aggiunto all'importazione manuale — un solo punto per ogni origine — costo: nessuno
- Task 2: Ruling: test «payload senza contatti» non duplicato: già coperto da test_referent_name_not_sent_to_ai e dai test della Fase 5 (T12)
- Task 3: Ruling: la pulizia giornaliera si registra all'import di contacts.cleanup, importato dalla route dei contatti (T5) — evita import circolari dal pacchetto — costo: se la route non viene importata, nessuna pulizia (verificato in T5)
- Task 4: Ruling: companies/exclusions.py non modificato — block() esistente basta, set_status lo chiama — costo: nessuno
- Task 5: Ruling: elenco e inserimento su /profiles/{id}/address-book (non /contacts) — /profiles/{id}/contacts esiste già per i recapiti del profilo (profile_data.py) — costo: nome URL diverso dal piano
- Task 5: Ruling: «origine di ogni dato» = elenco dei collegamenti con origine, URL e data (non per singolo campo) — tracciare ogni campo richiederebbe una tabella in più — costo: non si vede quale origine ha dato il nome
- Task 6: Ruling: il test non verifica che azienda e ruolo arrivino in chiaro al provider — la pseudonimizzazione li sostituisce (<NOME_n>), comportamento più prudente; la bozza resta generica — costo: bozza meno specifica sull'azienda
- Task 7: Ruling: mockup non letto (artefatto HTML pesante); grafica dalla guida di stile e dalle pagine esistenti (filtri come la Dashboard) — costo: possibili differenze dal mockup se Contatti era disegnata
- Task 7: Ruling: E2E «filtro Non contattare» verifica che il contatto non bloccato sparisca; il blocco dalla scheda è provato in T8 — costo: nessuno
- Task 8: Ruling: E2E con bozza e invio simulati (route mock) e chiamata/promemoria/blocco sul backend vero — l'invio vero richiede SMTP — costo: l'invio reale è coperto solo dai test backend
- Task 9: Ruling: una sola migrazione 0056 alla fine del T10 (Note, NoteVersion, NoteLink) — i test usano create_all — costo: nessuno
- Task 9: Ruling: prune delle versioni chiamato dalla pulizia giornaliera (aggancio nel T10 insieme a drop_orphans)
- Task 10: Ruling: logica dei collegamenti in notes/links.py, esposta da notes.service (file brevi) — costo: nessuno
- Task 11: Ruling: stato del pannello aperto tenuto nel layout (non in un archivio): resta aperto cambiando pagina, si chiude ricaricando — la spec chiede solo il cambio di pagina — costo: dopo un ricaricamento va riaperto
- Task 12: Ruling: anchor calcolato sul testo semplice dell'editor (non sul Markdown); lo stato usa una finestra di ±40 caratteri, che assorbe la differenza — costo: con molti asterischi prima del pezzo un «modificato» può diventare «rimosso»
- Task 12: Ruling: GET /notes/{pid}/links senza filtri = tutti i collegamenti (per l'evidenziazione) — un endpoint in meno — costo: nessuno
- Task 12: Ruling: E2E cronologia con versioni simulate (non si creano versioni di ieri dall'interfaccia); il ripristino vero è nei test backend — costo: nessuno

## Decisioni della revisione finale
- collegamenti verso un annuncio scartato restano (l'annuncio esiste ancora); spariscono solo alla cancellazione (AP §5 dice «cancellare») — costo: riquadro «Dagli appunti» visibile anche su annunci scartati
- unione con recapiti diversi: il secondo recapito va in alt_values (riconosciuto da deduplica e blocco) invece di rifiutare l'unione — costo: la tabella mostra solo il recapito principale
- «Riattiva» toglie anche i blocchi dell'azienda nati da quel contatto — scelta esplicita dell'utente — costo: si sblocca anche l'azienda se l'utente voleva solo correggere il contatto

## Problemi minori rinviati (tutti risolti dopo la chiusura della fase)

Ognuno ha il suo test in `backend/tests/contacts/test_minors.py` oppure negli E2E (`contacts.spec.ts`, `notes.spec.ts`).
- Versione degli appunti: `UPDATE … WHERE version` atomico.
- I contatti delle fasi precedenti vengono importati in rubrica dalla pulizia giornaliera (idempotente).
- Candidatura veloce e sollecito ora producono l'evento «email inviata».
- Rimbalzi e «non contattare» si riconoscono anche per le email della rubrica (`mail/signals.py` condiviso).
- Telefono non valido → 422 chiaro; recapito già usato da un altro contatto → 409 con l'invito a unire.
- Proposte di unione: si sceglie quale tenere, c'è una conferma e il pulsante «Non sono la stessa persona».
- «Non contattare» vale per tutti i profili della stessa casella.
- Il riquadro «Testo non salvato» resta anche chiudendo il pannello; una bozza nata su una versione vecchia
  compare lì invece di sparire.

Elenco originale:
- controllo di versione degli appunti non atomico (due PUT simultanei)
- nessuna importazione in rubrica dei JobContact/CompanyContact delle fasi precedenti
- invii di candidatura veloce e solleciti non creano l'evento «email inviata»
- rimbalzi e «non contattare» riconosciuti solo per le email dell'outreach, non per «Scrivi email»
- telefono non valido gestito in modo incoerente tra creazione e modifica; PATCH con recapito di un altro contatto crea un duplicato
- proposte di unione non scartabili, senza conferma né scelta del contatto da tenere
- «Non contattare» vale per profilo ma la casella email è per utente
- testo del riquadro «Testo non salvato» solo in memoria; bozza locale con versione diversa scartata senza avviso
