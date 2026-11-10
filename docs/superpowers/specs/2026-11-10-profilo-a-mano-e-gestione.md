# Profilo a mano, gestione profili, risposta alle offerte, annunci scartati — Specifica di design

Domande di chiarimento con risposta dell'utente: 10/11/2026. Riuso: `docs/riuso/2026-11-10-profilo-a-mano.md`.
Piano: `docs/superpowers/plans/2026-11-10-profilo-a-mano-e-gestione.md`.
Riferimenti: spec principale §6.2 (scheda, provenienza), §7.5 (scarti), §11 (modello dati); `docs/design/guida-stile.md`.

Le **scelte dell'utente** sono riportate così come date. Le voci segnate **[da approvare]** sono dettagli decisi
nello spec: l'utente li conferma o li cambia insieme al piano.

## Regole comuni alle quattro funzioni
- Nessun campo è obbligatorio: un valore vuoto (`""`, spazi, elenco vuoto) diventa `null` e non rompe nulla.
- Nessuna chiamata AI nuova e nessun testo nuovo verso il cloud. L'unica chiamata AI resta quella che esiste già per
  la bozza dell'offerta (`negotiate.draft` → `run_role`, che passa da `privacy.pseudonymize()`).
- Ogni API passa da `get_owned_profile` (o da `_app` per le offerte): un profilo di un altro utente risponde 404.
- Doppio clic: il pulsante si spegne mentre la richiesta è in corso. Il server controlla lo stato atteso (regola 61),
  quindi la seconda richiesta non fa danni.
- I componenti usati sono quelli del kit comune: `useConfirm()`, `errorText()`, `EmptyState`, `Switch`, token dei
  colori e Dialog di shadcn. Le notifiche brevi usano `sonner`, già presente.

---

## 1. Scheda compilata a mano: modifica per sezione

**Scelte dell'utente.** «Modifica» e «+ Aggiungi» con un piccolo modulo per ogni sezione; salvataggio immediato
con «inserito da te» (`source.manual`); il nome della procedura guidata va nella scheda; il messaggio dei documenti
non leggibili porta a questi moduli.

### Comportamento
- In `SheetDetails`, accanto al titolo: «Modifica» per **Dati personali** e **Disponibilità**, «+ Aggiungi» per
  le sezioni a elenco; ogni voce ha una matita con l'etichetta «Modifica voce».
- Il modulo si apre in una finestra (Dialog), a tutto schermo sul telefono. I pulsanti sono «Salva» e «Annulla».
  Nelle voci già salvate c'è anche «Elimina questa voce», con una conferma: «Eliminare questa voce dalla scheda?».
  **[da approvare]** L'utente aveva chiesto solo «Modifica» e «Aggiungi»: «Elimina» è un'aggiunta proposta.
- Dopo il salvataggio la finestra si chiude, compare il messaggio breve «Salvato» e accanto alla voce appare
  «inserito da te».
- **Campi** (etichette in italiano, mappati sullo schema JSON Resume esteso):
  - **Dati personali:** Nome e cognome, Email, Telefono, Comune (`location.city`), «Presentazione breve»
    (`summary`), Titolo professionale (`label`), Data di nascita.
  - **Esperienze:** Azienda, Ruolo, Luogo, Tipo di contratto, Dal (mese), Al (mese) con la casella «Lavoro qui
    ancora». Poi Descrizione e «Cosa facevi», un punto per riga (`highlights`).
  - **Studi:** Scuola o ente, Titolo, Indirizzo/materia, Dal, Al, Voto.
  - **Competenze:** Nome, Livello, Parole chiave (separate da virgola).
  - **Lingue:** Lingua e Livello, da scegliere tra A1, A2, B1, B2, C1, C2 e Madrelingua.
  - **Certificati:** Nome, Ente, Data.
  - **Patenti:** categorie da caselle (AM, A1, A2, A, B, BE, C1, C1E, C, CE, D1, D, DE), interruttore «CQC» e
    Scadenza.
  - **Attestati:** Nome, Ente, Data, Scadenza.
  - **Disponibilità:** testo libero (esempi: «subito», «turni», «weekend»).
- Le date si inseriscono con il selettore del mese (`AAAA-MM`) e vengono salvate come testo, come oggi.
- **Errori nel modulo:** voce tutta vuota → «Scrivi almeno un campo»; email sbagliata → «Controlla l'email
  (esempio: nome@dominio.it)»; troppo lungo → «Testo troppo lungo (massimo N caratteri)». **[da approvare]**
  Limiti: 200 caratteri per i campi brevi, 2.000 per descrizione e presentazione, 30 punti o parole chiave.
- **Voce da un documento poi modificata:** diventa dell'utente (`source = {document_id: null, manual: true}`),
  quindi resta se si elimina il documento; una proposta futura che la contraddice va in «Da controllare» e non la
  sovrascrive (come oggi con `conflicts()`). **[da approvare]**
- **Dati personali, provenienza:** `Basics` non ha `source`. Si aggiunge `basics.manual_fields: list[str]`, che
  elenca i campi scritti a mano. «inserito da te» compare accanto a ciascuno di quei campi. Svuotare un campo lo
  toglie anche dall'elenco.
- **Procedura guidata (passo «Nome e cognome»):** `POST /profiles` riceve anche `full_name`. Il server scrive
  `basics.name` e `manual_fields: ["name"]` nella stessa transazione, così «Mancano: nome» scompare.
- **Profili già esistenti con il nome solo in `Profile.name`:** nel modulo dei Dati personali, se il nome è vuoto,
  compare un pulsante «Usa "<nome del profilo>"» che riempie il campo. Il nome si salva solo con «Salva»: niente
  copia automatica, perché il nome del profilo può essere «Magazziniere». **[da approvare]**
- **Link della completezza:** «Mancano: nome» porta a `/profilo?modifica=basics` e apre subito il modulo. Lo stesso
  vale per esperienze (`work`), studi (`education`) e competenze (`skills`), che aprono «+ Aggiungi».
- **Documenti non leggibili** (`MANUAL_MESSAGE`): nell'Archivio, sotto il documento, «Non riesco a leggere il
  testo di questo file.» e il pulsante «Inserisci i dati a mano» («installa Tesseract» va in `<Technical>`). Il
  pulsante chiede «Cosa contiene questo documento?» (Esperienza, Studi, Attestato, Patente, Lingua, Certificato,
  Dati personali) e apre il modulo scelto. Il server espone `needs_manual: bool`: il frontend non confronta testi.
- CV e lettera diventano «da aggiornare» da soli, perché il loro `sheet_hash` cambia. Una modifica a mano non
  avvia task AI.

### API e modello dati
- Nessuna tabella nuova. La scheda resta in `Profile.sheet` (JSON) e si aggiunge solo `Basics.manual_fields`.
- La logica sta in `profiles/manual.py` (interfaccia piccola: `add_item`, `update_item`, `remove_item`,
  `update_basics`, `set_availability`). Riusa `Patch`/`apply_patch` con `Source(manual=True)` e le regole di
  pulizia (spazi tolti, vuoto = `null`).
- La PR #92 aggiunge `PUT /profiles/{id}/sheet/{section}` in `routes/cv_studio.py`, che sostituisce un'intera
  sezione. Lo si riusa per `basics` e lo si estende a `disponibilita`. La sua logica si sposta in
  `profiles/manual.py`, così le due route condividono una sola implementazione e si aggiorna `manual_fields`.
- Endpoint nuovi per le voci degli elenchi (`section` ∈ work, education, skills, languages, certificates, patenti,
  attestati; altrimenti 404 «Sezione della scheda sconosciuta»):
  `POST …/sheet/{section}/items` `{value}` (aggiunge), `PUT …/items/{index}` `{before, value}` (modifica),
  `POST …/items/{index}/remove` `{before}` (elimina); tutti rispondono con la `Sheet` aggiornata.
  `before` è la voce come la vedeva il client, senza `source`: se quella attuale è diversa o l'indice non esiste
  più → 409 «La scheda è cambiata nel frattempo (per esempio per un documento appena letto). Riapri la voce e
  riprova.» Copre il doppio clic e la scrittura contemporanea di `auto_accept`.
- `ProfileCreate.full_name: str | None` (max 120). `DocumentOut.needs_manual: bool`.
  `ProfileMissingField.link` porta il parametro `?modifica=`.

### Casi limite
- **Scheda vuota** (`{}`): «+ Aggiungi» crea la prima voce; il modulo dei Dati personali salvato tutto vuoto
  lascia `basics` vuoto senza errori.
- **Indice fuori dall'elenco o sezione inventata:** 409 o 404, mai 500.
- **Campi in più nel corpo:** vengono ignorati (`extra="ignore"`). `source` inviato dal client viene ignorato: lo
  decide sempre il server.

### Privacy e fedeltà
- Si salva solo ciò che l'utente scrive; l'app non completa né riformula nulla.
- I nuovi endpoint non chiamano l'AI. Un test con il provider finto controlla che `fake.calls` resti vuoto.

### Test
- **Backend:** aggiunta, modifica ed eliminazione per ogni sezione con `source.manual`; voce da documento
  modificata che sopravvive a `keep_data=false`; 409 (`before` diverso, indice fuori); 422 (voce vuota, email);
  404 (altro utente); `full_name` → completezza senza «nome»; `manual_fields` svuotato; nessuna chiamata AI.
- **Frontend** (unità ed E2E con `page.route`): aggiunta con «inserito da te»; `?modifica=basics` apre il modulo;
  «Inserisci i dati a mano» apre la scelta; con un 409 il messaggio compare e il modulo resta aperto.

---

## 2. Gestione dei profili: finestra «Gestisci profili»

**Scelte dell'utente.**
- La finestra si apre dal selettore e permette di creare, rinominare ed eliminare un profilo. Sostituisce
  `window.prompt`.
- Prima di eliminare mostra cosa si perde e chiede di scrivere il nome del profilo.
- L'ultimo profilo non si può eliminare.

### Comportamento
- **Selettore** (`ProfileSelect`, dal branch `fix/interfaccia-telefono`): l'ultima voce diventa «Gestisci
  profili…» al posto di «+ Nuovo profilo…». Sceglierla apre la finestra e il selettore torna sul profilo attivo.
- **Finestra «Gestisci profili»:** elenco dei profili («attivo» su quello in uso), con «Rinomina» ed «Elimina» per
  riga; in fondo «Nome del nuovo profilo» e «Crea profilo». Il profilo creato diventa subito attivo, come oggi.
- **Rinomina:** il nome diventa un campo modificabile, con «Salva» e «Annulla» (Invio salva, Esc annulla).
- **Nomi:** spazi ai lati tolti, da 1 a 120 caratteri; vuoto → «Scrivi un nome»; un nome già usato dallo stesso
  utente (senza distinguere maiuscole) → «Hai già un profilo con questo nome». **[da approvare]**
- **Elimina:** seconda finestra «Eliminare il profilo «X»?» con il testo «Si perdono per sempre: 12 annunci,
  3 candidature, 5 documenti, 4 contatti. Spariscono anche la scheda, le preferenze e le fonti di questo profilo.
  Gli altri profili non cambiano.» I conteggi a zero non si mostrano; tutti a zero → «Il profilo è vuoto: non si
  perde nessun dato.» Sotto, «Per confermare scrivi il nome del profilo: X»; il pulsante rosso «Elimina per
  sempre» si accende solo se il nome coincide (spazi ai lati e maiuscole ignorati). **[da approvare]**
- **Ultimo profilo:** «Elimina» è spento e accanto compare «È il tuo unico profilo: non si può eliminare».
- **Eliminazione del profilo attivo:** si passa al primo profilo rimasto, le query del profilo eliminato escono
  dalla cache, compare «Profilo «X» eliminato» e si resta sulla pagina. Nelle altre schede del browser
  `useActiveProfile` ripiega già su `list[0]`.

### API e modello dati
- **Nessuna migrazione.**
- `GET /profiles/{id}/delete-summary` restituisce `ProfileDeleteSummary {jobs, applications, documents, contacts}`.
  I conteggi si fanno con `count()`, senza caricare le righe.
- **`DELETE /profiles/{id}?confirm=<nome>`:** nome diverso → 422 «Il nome non coincide»; unico profilo del
  proprietario → 409 «È il tuo unico profilo: creane un altro prima di eliminarlo»; task `running` con quel
  `payload.profile_id` → 409 «C'è un lavoro in corso su questo profilo: riprova tra qualche minuto». I task
  `queued` del profilo e dei suoi documenti vengono cancellati.
- **Privacy, file su disco** (oggi restano orfani): dopo il commit si cancellano `data/files/<profile_id>/`,
  `forms/<application_id>/` e `screenshots/<application_id>/` delle sue candidature. È una pulizia «best effort»:
  un file mancante non è un errore. La categoria protetta nella cassaforte si cancella come oggi.
- `POST /profiles` e `PATCH /profiles/{id}` rispondono 409 con un nome doppio. Le righe collegate si cancellano già
  da sole (`ondelete=CASCADE`, `PRAGMA foreign_keys=ON`).

### Casi limite
- **Doppio clic su «Elimina per sempre»:** il secondo DELETE riceve 404. Il frontend lo tratta come «già
  eliminato» e aggiorna l'elenco.
- **Profilo di un altro utente:** 404 sia sul riepilogo sia sul DELETE. `GET /profiles` mostra solo i profili
  propri. L'amministratore mantiene l'accesso di oggi via `get_owned_profile`.
- **Profilo con nome vuoto** (dati vecchi): viene mostrato come «Profilo senza nome». Per confermare
  l'eliminazione si scrive «Profilo senza nome».

### Test
- **Backend:** conteggi del riepilogo; 422 (nome sbagliato); 409 (ultimo profilo, task `running`, nome doppio);
  task `queued` rimossi; file del profilo cancellati e quelli degli altri intatti; 404 (altro utente).
- **Frontend:** crea, rinomina, elimina; pulsante spento finché il nome non coincide; dopo l'eliminazione del
  profilo attivo si passa al primo rimasto; nessun `window.prompt` nel codice.

---

## 3. Risposta a un'offerta anche senza AI

**Scelte dell'utente.**
- Il campo di testo c'è sempre; se l'AI è disponibile, lo riempie lei.
- Il testo si salva come bozza dell'offerta e resta dopo la chiusura.
- Dalla bozza si può copiare o inviare.

### Comportamento
- **`Negotiate`:** il campo «La tua risposta» è sempre visibile. Ha il segnaposto «Scrivi qui la risposta
  all'azienda. Si salva da sola.» e all'apertura mostra la bozza salvata.
- **Salvataggio automatico:** parte 1 s dopo l'ultima modifica e mostra «Salvataggio…» e poi «Salvato» solo dopo la
  risposta del server (regole 62–63). Alla chiusura del pannello si invia ciò che è in attesa.
- **Pulsante «Scrivi con l'AI»** (oggi «Prepara la bozza»): compare solo con almeno una connessione AI
  (`GET /ai/connections`); altrimenti «Nessuna AI collegata: scrivi qui la risposta. Puoi collegarne una nelle
  Impostazioni.» Con un testo già presente chiede «Sostituire il tuo testo con una bozza scritta dall'AI?». Il
  testo dell'AI entra nel campo e si salva come ogni modifica. L'AI non riempie il campo da sola all'apertura,
  perché la casella «Posso citare le altre proposte» va scelta prima. **[da approvare]**
- **Se l'AI fallisce:** compare il messaggio del server (es. «AI non disponibile: scrivi il testo a mano») e il
  testo già scritto resta.
- **«Copia» e «Scrivi email»:** sono attivi quando il testo non è vuoto. Dopo l'invio la bozza resta salvata.

### API e modello dati
- **`OfferDetails`:** si aggiungono `bozza: str | None` (max 5.000 caratteri) e `bozza_at: datetime | None`.
  La migrazione prende il numero libero quando viene scritta (dopo la `0082` della PR #92).
- **`OfferIn.bozza`:** si aggiunge e `bozza` entra in `EDITABLE`, ma non in `origine` (non è un dato dell'offerta).
  Si salva con il `PUT /applications/{id}/offer` che esiste già. Un testo vuoto viene salvato come `null`.
- **Lettura:** `details` nel confronto delle offerte porta già l'intera riga; `Negotiate` riceve `details.bozza`.

### Privacy e casi limite
- La bozza resta nel DB locale. Non entra in nessun payload AI: `negotiate.draft` non la legge.
- Se la bozza supera 5.000 caratteri, la risposta è 422 «Testo troppo lungo (massimo 5.000 caratteri)».
- Senza una riga `OfferDetails`, `prefill` la crea come oggi.
- Una candidatura di un altro utente → 404.

### Test
- **Backend:** salva e rilegge; vuoto → `null`; niente `origine`; 404 (altro utente); il payload di `draft` non
  contiene la bozza (provider finto); migrazione up → down → up.
- **Frontend:** campo visibile senza AI; salvataggio automatico; testo ritrovato alla riapertura; conferma prima
  di sostituire; «Copia» senza AI.

---

## 4. Annunci scartati: filtro e «Annulla»

**Scelte dell'utente.**
- Subito dopo uno scarto compare per qualche secondo «Scartato · Annulla».
- C'è un filtro «Scartati» con il pulsante «Ripristina».
- Il ripristino toglie lo scarto anche da ciò che l'app ha imparato.

### Comportamento
- **Avviso dopo lo scarto** (sonner): compare dopo la risposta del server, dice «Annuncio scartato» e ha l'azione
  «Annulla». Dura 8 secondi. **[da approvare]**
- **«Annulla»:** rimette lo stato che l'annuncio aveva prima («nuovo» o «salvato»).
- **Filtro «Scartati (N)»**, ultimo in `annunci.tsx`: solo gli scartati, con le altre regole di visibilità di
  oggi (esclusi e non più attivi restano nascosti). Ogni scheda mostra «Scartato: <motivo> · <quando>» e un solo
  pulsante, «Ripristina» (porta a «nuovo», poi «Annuncio ripristinato»). Elenco vuoto → `EmptyState` «Nessun
  annuncio scartato.»
- **Apprendimento:** si usa lo stesso endpoint, `POST /jobs/{job_id}/status`. Quando l'annuncio era scartato,
  questo endpoint chiama già `learning.revert_discard`, che toglie il contributo dello scarto da
  `Profile.learned`.

### API e modello dati
- **Nessuna modifica.** `GET /profiles/{id}/jobs` restituisce già gli annunci scartati, e il filtro resta nel
  frontend.

### Casi limite
- **Doppio clic su «Annulla» o «Ripristina»:** la seconda chiamata trova lo stato già cambiato, salta
  `revert_discard` e non tocca `learned`.
- **Annulla dopo che l'annuncio è stato scartato due volte:** `record_discard` ha già annullato il primo
  contributo, quindi il conteggio resta giusto.
- **Profilo vuoto o senza annunci:** il filtro mostra «Scartati (0)» e `EmptyState`.
- **Annuncio di un altro utente:** 404, perché `get_owned_profile` è già nella route.

### Test
- **Backend** (API): dopo scarto e poi ripristino, `learned` è uguale a prima dello scarto; il doppio ripristino
  è idempotente; 404 con un altro utente.
- **Frontend:** avviso dopo lo scarto e «Annulla» che rimette «salvato»; «Ripristina» nel filtro «Scartati»;
  l'annuncio ripristinato torna in «Tutti».

---

## Mockup («Anteprima UI»)
La regola chiede di disegnare solo ciò che cambia il percorso o la disposizione di una pagina.
- **«Gestisci profili»: no.** Finestra standard (elenco, due azioni, una conferma), usata di rado; non cambia la
  disposizione di nessuna pagina.
- **Moduli della scheda: sì, un solo riquadro «Profilo → Aggiungi esperienza».** È il modulo più complesso (punti
  ripetibili, «Lavoro qui ancora», mesi) e la schermata più usata da chi ha documenti illeggibili. Da disegnare in
  finestra (desktop) e a tutto schermo (telefono), con «Modifica»/«+ Aggiungi» nei titoli delle sezioni e
  «inserito da te» accanto alla voce; stile della guida («Salva» primario, «Annulla» secondario, «Elimina questa
  voce» rosso). Si aggiunge all'artefatto in M5: questo spec non lo modifica.
- **Bozza dell'offerta e filtro «Scartati»: no.** Un campo e un filtro su pagine già disegnate: restano nello spec.
