# Rifinitura: punti aperti dopo i voti dei critici

Per ogni tappa: cosa il critico ha segnalato e non è stato chiuso nella tappa, con dove va.

## R8 (Candidature, Aggiungi, anteprima dell'invio): critico 7/7/7, senza bloccanti

Chiusi nell'ultimo giro (06/12/2026): nel pannello della bozza «Stato» è il menu del progetto (`Select`) e la data
del colloquio è il campo data del progetto con l'ora in un menu (niente `datetime-local`); «Elimina bozza» sta in
fondo, sotto una linea; l'elenco a 1366×768 ha 8 px in meno sopra le linguette (la settima riga finisce a 47 px dalla
barra di stato). Immagini rifatte in `docs/prove/ridisegno/R8/`.

Non chiusi qui: tutti i punti sono passati in R8b (06/12/2026), con il criterio del voto finale, in
`docs/design/migliorie/R8b-lista.md`.


## palette

- **Barra di stato, «scorciatoie» (controllo del 06/12/2026, 1366×768, tema scuro):** nessun difetto. A pannello
  chiuso «? scorciatoie» e «Ctrl K cerca o esegui» sono interi e distanziati. Nella schermata con l'Assistente aperto
  la parte destra della barra è coperta dal pannello laterale (è lo strato scuro del pannello, non un troncamento).
  Nessuna modifica a `StatusBar.tsx` (è dove interviene R9, spesa AI).
- **«Cerco…» nella palette:** compare anche durante l'attesa prima della richiesta (`isSearching`), non solo a
  richiesta in volo; prova `palette-firma.test.tsx`.

## R10 — da chiudere (voci rimaste aperte da R8b, decisione della regia del 06/12/2026)

Queste voci si chiudono in R10, non in tappe nuove. Nessuna rompe un flusso: dove la funzione non c'è,
il riquadro manca (nessun pulsante morto) e nulla parte da solo.

| Voce | Perché non fatta |
| --- | --- |
| 8 «Da solo» (F20-F22): impostazioni, limiti, annullamento a 10 minuti (flusso 8, non costruito) | senza un motore degli invii in coda non si prova che nulla parta in automatico; resta spento. Quando si costruisce serve il test «zero invii senza ok» |
| 9 (F24) «Inviata (segnata da te)» che si chiude con l'email | serve la lettura della posta |
| F26 copia intera dell'annuncio nella pagina | il link «copia salvata il …» c'è; la copia intera no |
| «Chi conosco qui» | nessun dato di rete |
| 22 Aziende (R10(a): numeri sulle linguette e filtro per nome o comune), 23 agenzie e mappe ATS (F45-F47) | restano: elenco a due colonne con annunci, candidature e contatti per azienda, «Ordine: ultimo contatto» ed «Esclusa» (servono i conteggi per azienda dal server); agenzie (iscrizione, referente, richiamo) e mappe ATS: nessun dato nel backend, nessun pulsante finto. **22, backend necessario** (critico R10(a)): il legame annuncio/candidatura → azienda manca (le aziende degli annunci sono solo testo in `Job.data`); serve una rotta `GET /profiles/{id}/companies/overview` che raggruppa per `name_norm` annunci aperti (`JobMatch`), candidature, contatti (`Contact.company_id` o `company_name`), ultimo contatto (massimo tra `ContactEvent`, `Outreach.sent_at`, candidatura inviata) e «Esclusa» (`CompanyBlock`); per le note per azienda una colonna `notes` su `Company` (migrazione) e, per «Riporta nelle ricerche», `DELETE /companies/{id}/block`. **23, backend necessario**: tabella `AgencyEnrollment` (profilo, azienda o agenzia, iscritto il, referente, telefono o email, richiamare il, note) con CRUD e un promemoria sullo scheduler dei `Reminders`; per le mappe ATS un elenco azienda → sistema (Greenhouse, Lever…) con `source_url` (oggi `cv/ats.py` riguarda solo il formato del CV). Sono una PR a parte |
| R9c «Riprova adesso» / «Riprovo da solo alle HH:MM» / «Riprova dopo» (minuti) per una fonte in errore | `run_search` gira per profilo, non per fonte: non c'è una rotta che legga una sola fonte (verificato con grep, 06-07/12/2026). Serve un parametro `source_id`, un lavoro in coda con attesa ed esito, l'orario del prossimo tentativo e il campo «Riprova dopo» (minuti) per fonte. Niente pulsanti finti nel frattempo: la riga mostra «N errori di fila» e «Spenta dopo N errori di fila» |
| R9c2-1 privacy: `quick_apply` salva `user.email` nell'audit «candidatura_email» | stesso difetto di R9b-11 (l'email resta nel database): salvare il nome o «Amministratore», con test; da chiudere in R10 (registro: R9c2-1) |
| R9c «Frequenza» per fonte | il backend ha una sola frequenza globale; un campo per fonte tocca `Source.config`, lo scheduler e le impostazioni di R9b |
| R9c «Limite richieste» per fonte | nessun limite per fonte nel backend: campo nuovo, lettura nel giro di ricerca e controlli, con test |
| R9c immagini «dopo» a 1366×768 (`docs/prove/ridisegno/R9c/`) | immagini R9c da rifare: servono backend e Vite insieme con un profilo finto di fonti rotte (due server, oltre il limite di uno); il critico ha giudicato dal codice |
| R9d immagini a 1366×768 (`docs/prove/ridisegno/R9d/`) | non fatte: servono backend, Vite e Chromium insieme con un profilo finto di fonti da remoto con conteggi; da rifare in R10 con memoria libera |
| R9d fuso orario (F58) | contato solo dove l'API lo dà (Himalayas, `timezoneRestrictions`); le altre fonti non lo espongono, quindi per loro quel motivo non esiste |
| R9b F50 «Molto grande» | è uno zoom CSS su tutta la pagina (1,15 e 1,3), non una ridisposizione: barra a icone ed elenco sopra il dettaglio restano da fare; non provato dal vivo a 1366×768 |
| R9b Cassaforte «Aperta dalle…» e «Reimposta le chiavi» | il backend non salva l'ora dello sblocco (`/vault/status` dà solo sì/no): serve un dato nuovo |
| R9b immagini «dopo» del terzo giro (`docs/prove/ridisegno/R9b/`) | servono backend e Vite insieme (due server), troppa memoria sul PC; il formato date è per browser e non per utente |
| R9d `domains.py` SHARED_HOSTING parziale (revisione di sicurezza) | mancano per esempio `*.wordpress.com` e `*.pythonanywhere.com`: da completare l'elenco degli host condivisi || R9d `_http` in `sources_learn.py` e userinfo (revisione di sicurezza) | non rifiuta lo userinfo (`https://ditta.it@evil.com`): da rifiutare con test |

Chiusi nel secondo giro (06/12/2026): «Simula 10 minuti» in testata, tipo come barra unita, confronto delle offerte su
tre colonne con il migliore evidenziato, «Prossimo passo» su una riga e Canale intero, «Chi chiama» con nome, email e
telefono, campo RAL salvato, riquadri vuoti con «Prepara» o «Collega un'AI». Chiusi nel terzo giro: tipo del colloquio
con un solo campo «Perché questo tipo», «Prossimo passo» a capo su due righe senza ellissi, spazio in fondo al
dettaglio. Non fatto di proposito: «Prepara» automatico al primo ingresso, perché spenderebbe soldi (AI in cloud) senza
un clic dell'utente.

## R9 (chiavi, spesa AI, agenda, criteri): critico 8/8/8, senza bloccanti

Secondo giro (06/12/2026). Corretto: «Da fare oggi» non ripete colloqui e scadenze già nell'agenda; l'agenda sta a
tutta larghezza sopra «Nuovi annunci migliori», con il prossimo impegno in evidenza.

| Punto | Perché resta aperto | Dove |
| --- | --- | --- |
| Pagina Valutazione con i selettori dei livelli di criteri e affidabilità | il backend è pronto, mancano le schermate | R9b |
| Mini-barre nei riquadri dei numeri | solo grafica, nessun dato nuovo | R9b |

Cosa manca per il 9 (voto del critico, 06/12/2026). Ripetizione di «Da fare oggi» e posizione dell'agenda sono già corrette
nel secondo giro; restano:

| Asse | Manca | Chi lo chiude |
| --- | --- | --- |
| Grafica | Mini-barre nei riquadri dei numeri | R9b (`R9b-lista.md`, Pannello) |
| Profondità | Pagina Valutazione con i selettori dei livelli e dell'affidabilità; «Distanza» su «Conta» | R9b (`R9b-lista.md`, Valutazione) |
| Comodità | Con la pagina Valutazione l'utente può cambiare i criteri da solo; ripetizione agenda/«Da fare oggi» da riprovare nel Collaudo | R9b, poi R10 |

## R9b (Impostazioni, Valutazione, Registro)

Vanno a R10: la ridisposizione della leggibilità (F50: barra a icone, elenco sopra il dettaglio; ora la dimensione
del testo ingrandisce soltanto) e l'ordine dell'agenda con il blocco largo, dopo l'unione di R8b.
