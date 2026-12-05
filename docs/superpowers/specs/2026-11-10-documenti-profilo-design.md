# Documenti, Profilo, CV, lettera e avanzamento (Fase 9) — Specifica di design

Approvata dall'utente il 2026-11-10 (flusso: idee → spec → ricerca di riuso → piano → approvazione).

## Contesto
L'utente vuole:
- **Documenti:** vedere ed eliminare un documento (oggi c'è solo «Scarica») e seguire le fasi dell'analisi AI mentre
  avviene.
- **Profilo:** mostrare tutti i dati estratti dai documenti.
- **CV:** un CV da visualizzare che si aggiorna da solo quando arrivano dati nuovi utili.
- **Lettera:** un'area con una lettera di presentazione rigenerata dopo ogni caricamento con dati utili.
- **Ricerca:** un pulsante ben visibile per avviare la ricerca annunci.

Chiede anche di lavorare sempre così: idee → spec → ricerca di riuso → piano → approvazione, e di farne una regola.

### Risposte dell'utente (fase idee)
- **Aggiornamento automatico** con tetto mensile di spesa AI, modificabile. Superato il tetto, chiede.
- **Lettera:** generale, più un pulsante «Adatta a un annuncio» per farne una specifica.
- **Visualizzazione:** anteprima nella pagina (pannello), con Scarica ed Elimina.
- **Eliminazione:** chiede ogni volta se tenere o togliere i dati del profilo venuti da quel documento.
- **Proposte:** i dati senza conflitti entrano da soli (con la provenienza, annullabili); quelli in conflitto chiedono
  ancora conferma.
- **Ricerca:** nella pagina Annunci. Il pulsante esiste già (riquadro sotto il titolo): si sposta accanto al titolo e
  si aggiunge l'avanzamento.

### Cosa c'è già nel codice (esplorazione)
- **Documenti:**
  - upload cifrato, task `document.extract` → `document.analyze` (`documents/ingest.py`, `profiles/proposals.py`);
  - stato solo grossolano (`caricato`/`testo_estratto`/`analizzato`/`errore`), nessuna fase, `Task.progress` mai
    aggiornato;
  - niente route per eliminare o vedere, solo `GET /documents/{id}/download` come allegato.
- **Documenti d'identità:** controllo locale (MRZ), mai all'AI. Si mantiene.
- **Profilo:** `ProfileSheet.tsx` mostra solo esperienze (in parte), competenze, attestati, patenti e lingue. Non
  mostra basics, istruzione, certificati e disponibilità. La provenienza `Source{document_id}` è già salvata in ogni
  voce (`profiles/sheet.py:10-17`) ma non è mostrata.
- **CV:** «Genera CV» crea PDF e DOCX dalla scheda **senza AI** (`cv/render.py` `generate_cv`). Non c'è anteprima,
  non c'è un segno di «superato» e non c'è aggiornamento automatico. La traduzione inglese ha già una cache per hash
  della scheda (`CvTranslation`).
- **Lettera:** esiste solo legata a un annuncio (`applications/letter.py` `write_letter`) o a un'azienda
  (`companies/letter.py`). Nessuna lettera generale e nessun posto dove salvarla.
- **Aggancio unico dove la scheda cambia:** `accept_proposal` (`profiles/proposals.py:120-131`), che accoda già
  `profile.checks` in modo differito (`tasks.submit_debounced`).
- **Ricerca:** `SearchSummary.tsx` con «Avvia ricerca» in Annunci, attesa con `waitTask`.
### 1. Documenti: vedere, eliminare, seguire l'analisi
- **Archivio:** ogni documento ha «Visualizza», «Scarica» ed «Elimina».
- **Anteprima:** pannello laterale (Sheet di shadcn).
  - Il contenuto arriva da `GET /documents/{id}/view` (`inline`, con autorizzazione).
  - Il frontend lo scarica come blob:
    - PDF in un iframe senza sandbox;
    - immagini con `<img>`;
    - DOCX, TXT e MD come testo in `<pre>` (`GET /documents/{id}/text`).
  - Accanto, «Dati estratti»: le voci del profilo venute da quel documento.
  - Cassaforte chiusa → «Sblocca la cassaforte».
  - Un documento d'identità si vede (resta in locale) con l'avviso «solo su questo computer».
- **Elimina:** `DELETE /documents/{id}`.
  - Prima un dialogo con l'elenco dei dati venuti da quel documento: «Tieni i dati nel profilo» oppure «Togli anche
    questi dati».
  - **Si cancellano:**
    - il file cifrato;
    - le proposte in attesa;
    - i task in coda per quel documento;
    - i riferimenti nella scheda (provenienza);
    - gli eventuali `GeneratedCV` e i documenti di un gruppo fronte/retro.
  - **Si rifiuta (409)** se il documento è un CV generato in uso in una candidatura spontanea in coda.
- **Fasi dell'analisi:**
  - Nuovi campi `Document.phase` e `Document.progress` (0–100). Fasi: `caricato` 5 → `lettura del testo` 25 →
    `OCR` 40 → `controllo identità` 50 → `analisi AI` 60–90 → `proposte` 95 → `fatto` 100, oppure `errore` con il
    motivo.
  - Si aggiornano dentro `run_extract` e `run_analyze`.
  - L'upload restituisce i documenti creati: un primo PR leggero sul client.
  - Il frontend mostra per ogni file una barra con le fasi (stepper) e l'avanzamento in byte durante l'upload
    (`onUploadProgress` di axios, un file per richiesta).
  - Aggiornamento con polling ogni secondo solo mentre c'è un'analisi in corso; il resto resta com'è.
  - Fine analisi → notifica «Documento analizzato: N dati aggiunti, M da confermare».

### 2. Proposte automatiche
- Dopo `analyze_document`, le proposte **senza conflitto** si applicano subito: `accept_proposal`, con provenienza
  e annullabili da «Ultimi dati aggiunti» con «Annulla».
- Quelle **con conflitto**, o su campi sensibili (basics: nome, data di nascita), restano «da confermare».
- **Impostazione:** `auto_accept_proposals` (predefinita accesa), in Impostazioni › Generale › Dati.

### 3. Profilo: tutto quello che è stato estratto
- `ProfileSheet` mostra tutte le sezioni della scheda:
  - dati personali (basics);
  - esperienze con luogo, contratto, attività;
  - istruzione;
  - competenze con livello;
  - lingue;
  - patenti con scadenza;
  - attestati e certificati con ente e scadenza;
  - disponibilità.
- Ogni voce ha la sua etichetta di provenienza, «da: <nome documento>» oppure «inserito da te»; il clic apre
  l'anteprima del documento.
- Un campo vuoto mostra «—», mai un errore.

### 4. CV sempre aggiornato con anteprima
- **Anteprima:** «Genera CV» resta. Accanto, «Visualizza CV» apre l'anteprima PDF dell'ultimo CV nel pannello.
- **CV superato:** `GeneratedCV.sheet_hash` (hash della scheda usata). Se la scheda cambia, il CV risulta «non
  aggiornato».
- **Aggiornamento automatico:** dopo le proposte applicate (stesso differimento di `profile.checks`, nuovo task
  `cv.refresh`) si rigenera il CV generale nello stesso stile dell'ultimo, solo se l'hash è cambiato.
  - Il CV generale si rigenera **senza AI**, quindi non conta nel tetto.
  - La versione inglese, se l'utente l'aveva, sì.
- **Versioni:** si tengono le ultime 5 versioni del CV generale; le più vecchie si cancellano.

### 5. Lettera di presentazione nel profilo
- **Area «Lettera di presentazione»:** testo modificabile, «Copia», «Scarica PDF».
- **Lettera generale:** nuova skill `generale` del Copywriter, solo con fatti della scheda e i ruoli desiderati delle
  Preferenze, con la verifica di fedeltà.
  - Si rigenera dopo l'aggiornamento automatico quando sono entrati dati utili (`cv.refresh` → `letter.refresh`).
  - Non si rigenera se l'utente l'ha modificata a mano: compare «Ci sono dati nuovi: rigenera».
- **Adatta a un annuncio:** pulsante con la scelta tra gli annunci salvati. Riusa `write_letter`; la lettera adattata
  si salva a parte e non sostituisce quella generale.
- **Tetto di spesa:** nuova impostazione `auto_ai_monthly_cap_eur` (predefinita 2 €). La spesa del mese delle
  chiamate automatiche si somma da `AiCall` con `role` = copywriter e un'etichetta `auto`. Superato il tetto si
  mostra «Rigenera (costo stimato …)» e si aspetta il clic.
- **Quale modello usano gli automatismi** (decisione del 05/12/2026): la scelta fissa dell'utente per un ruolo vince
  sempre. Con l'abbonamento (0 €) i livelli scelgono per «consumo» (`usage` in `catalog/models.yaml`, non è un prezzo):
  economico → haiku, bilanciato → sonnet, qualità → opus (solo per le azioni manuali). Controlli del profilo
  (`profile.checks`, Revisore): haiku; con «qualità» seguono il livello → sonnet; contati come spesa automatica, a tetto
  raggiunto restano solo i controlli senza AI. Lettera automatica: sonnet con ogni livello.
  **Mai Opus in automatico** (D8): nei lavori partiti da soli (controlli, lettera, ricerca e scoperta programmate, posta,
  solleciti, riepilogo settimanale) il modello di punta (`top` nel
  catalogo, abbonamento e chiave API) non entra nemmeno di riserva, salvo scelta fissa del ruolo; se non resta nessun
  modello lo si dice. Le azioni manuali non cambiano, compreso il caricamento di un documento (lettura e analisi). Un lavoro automatico nuovo usa `ai.runner.unattended`.
- **Modello:** `ProfileLetter` (`profile_id`, `kind` generale/annuncio, `job_id`, `text`, `edited`, `sheet_hash`,
  `created_at`).

### 5b. Barra di avanzamento per ogni attesa (richiesta del 10/11)
Ogni volta che SearchJob lavora e si aspetta compare una barra di avanzamento con i dettagli: percentuale, fase
attuale e cosa ha già fatto (es. «Fonte 3 di 7: Indeed — 42 annunci raccolti»).
- **Backend, un solo meccanismo:**
  - `Task` riceve il campo `detail` (testo breve della fase) e la lista `steps` (fasi fatte con l'ora);
  - i task scrivono l'avanzamento con `tasks.report(progress, detail)`, una funzione di `core/tasks.py` disponibile a
    ogni handler;
  - `GET /tasks/{id}` restituisce progress, detail e steps.
- **Operazioni coperte:**
  - analisi dei documenti, ricerca annunci, scoperta delle fonti;
  - preparazione e invio delle candidature (veloci e spontanee), ricerca aziende;
  - controllo del profilo, generazione e aggiornamento di CV e lettera;
  - backup e ripristino.
  - Le operazioni brevi e sincrone (bozza di una email, verifica di una chiave) mostrano una barra «in corso» con la
    fase scritta («Scrivo la bozza…»), senza percentuale finta.
- **Frontend:**
  - un componente unico `TaskProgress` (barra, fase attuale, elenco delle fasi fatte, «Annulla» dove possibile);
  - `lib/waitTask.ts` lo alimenta: oggi aspetta solo la fine, domani passa anche progress e detail;
  - un'icona «Attività» nell'intestazione con il numero dei lavori in corso e il pannello che li elenca tutti, così
    l'avanzamento si vede anche cambiando pagina.
- **Test:**
  - un task di prova che chiama `report` tre volte → `GET /tasks/{id}` restituisce le fasi;
  - E2E: avvio della ricerca → barra con fase e percentuale → fine.

### 6. Ricerca annunci
- «Avvia ricerca» va accanto al titolo di Annunci, ben visibile.
- Sotto, l'avanzamento della ricerca: fonti lette N/M, annunci raccolti, valutati. Si usa `Task.progress`, aggiornato
  da `jobs/search.py` dopo ogni fonte.

### 7. Casi limite
- Cassaforte chiusa: anteprima ed eliminazione dicono di sbloccarla.
- Analisi in errore: la fase mostra il motivo e «Rianalizza».
- Documento d'identità: niente AI, fasi fino a «controllo identità».
- Nessuna AI configurata o tetto raggiunto: il CV si aggiorna lo stesso (non usa l'AI), la lettera aspetta il clic.
- Profilo senza dati: lettera non generata, con «Carica un documento o compila la scheda».
- Eliminazione mentre l'analisi è in corso: il task trova il documento mancante e si ferma (`{"skipped": True}`, già
  gestito).

### 8. Privacy
- **Anteprima:** il file decifrato passa solo al browser locale, mai all'AI.
- **Lettera:** passa da `run_role` (pseudonimizzazione) e dalla verifica di fedeltà, mai con dati dei documenti
  d'identità.

## M. Controllo di ogni azione e indagine dell'Assistente (subito dopo L)
**Richiesta:** a ogni clic SearchJob registra se è successo quello che doveva succedere. Se no:
- lo segna;
- lo segnala subito all'utente;
- chiede se far partire una ricerca.

È un compito dell'Assistente. Scelta dell'utente: l'Assistente indaga la causa e, quando serve (servizio esterno, es.
Gmail), cerca anche sul web.

**Come funziona:**
1. **Registro delle azioni:** tabella `ActionLog` in un modulo nuovo `assistant/actions`. Campi:
   - `profile_id`, `user_id`;
   - `action`: nome leggibile, es. «Avvia ricerca», «Collega Gmail»;
   - `endpoint` (metodo e percorso, senza parametri), `outcome` (ok | errore | esito_mancato), `http_status`;
   - `message`: corto, pseudonimizzato, senza password, chiavi né contenuto di documenti;
   - `task_id`, `at`.

   Si tiene 30 giorni (pulizia giornaliera). Resta solo in locale.
2. **Cosa si registra, senza toccare ogni pulsante:**
   - un osservatore unico nel frontend su `MutationCache` di TanStack Query, che copre ogni azione dell'utente. Il nome
     dell'azione viene da `meta: { action: "Avvia ricerca" }`, aggiunto alle mutation; senza `meta` si usa il percorso
     tradotto;
   - un task in background finito in errore (`core/tasks.py`, stato `error`) diventa «esito_mancato» dell'azione che
     l'ha avviato;
   - **controlli di esito** per le azioni importanti, dove l'HTTP 200 non basta:
     - «Avvia ricerca» con 0 fonti lette o tutte in errore;
     - «Collega email» con la verifica IMAP fallita;
     - «Genera CV» senza file;
     - «Invia candidatura» senza conferma SMTP;
     - analisi di un documento senza dati estratti.

     Ogni controllo è una piccola funzione `expect_*` nel backend che restituisce l'esito.
3. **Avviso immediato:** un esito non riuscito mostra subito un avviso fisso (toast di `sonner` con id fisso), con il
   motivo in italiano e due pulsanti: «Indaga» e «Ignora». Finisce anche in «Da fare oggi» e nella pagina Errori come
   errore dell'app (tipo `azione_fallita`, con la gravità).
4. **«Indaga» (Assistente):**
   - apre la chat con il contesto: azione, esito, messaggio, ultime righe utili del registro del server filtrate per
     quella richiesta, stato del task;
   - nuovo skill `roles/assistente/skills/indagine.md`: spiega la causa in parole semplici e propone la soluzione con
     un pulsante, se è un'azione dell'app (es. «Sblocca la cassaforte», «Apri Collegamenti › Gmail»);
   - se la causa è un servizio esterno (codici d'errore di Gmail, Tavily, OSRM…), fa una ricerca web con
     `jobs/websearch.get_backend()` con il solo messaggio d'errore tecnico, mai dati personali, e riassume le fonti
     trovate con i link;
   - l'esito dell'indagine si salva nell'errore (`proposal`), riusando il flusso del Correttore: «Applica» crea una
     regola, se si tratta di un agente AI.
5. **Privacy e costi:**
   - all'AI va solo il contesto tecnico, pseudonimizzato da `run_role`;
   - l'indagine parte solo al clic su «Indaga», con il costo stimato in € accanto al pulsante;
   - nessuna indagine automatica.

**Test:**
- una mutation fallita crea una riga `ActionLog` e l'avviso con «Indaga»;
- un task in errore diventa «esito_mancato»;
- `expect_search` con 0 fonti lette → esito mancato;
- il payload dell'indagine non contiene password, email né testo dei documenti (provider finto);
- la ricerca web riceve solo il messaggio tecnico;
- E2E: azione che fallisce → avviso → «Indaga» → chat con la spiegazione (AI finta).

## L. Email Gmail con password (correzione urgente, PR a sé)
**Problema segnalato:** l'utente inserisce la sua Gmail con la password e l'accesso non funziona.

**Cause trovate nel codice:**
- **Verifica incompleta:** `catalog/connector_setup.py:_verify_email` controlla solo l'accesso SMTP (`mailer.check_login`)
  e mai quello IMAP. Si può salvare un account che poi non legge le risposte.
- **Spazi nella password:** la password per le app copiata da Google ha gli spazi («abcd efgh ijkl mnop») e non viene
  pulita.
- **Messaggio grezzo:** l'errore del server arriva in inglese tecnico (es. «535 5.7.8 Username and Password not
  accepted»). Il consiglio per Gmail esiste solo per l'IMAP (`mail/imap.py:60` `login_error_message`), non per la
  verifica né per l'invio.
- **Due moduli diversi:** l'email si configura in due posti (Collegamenti › Gmail, 2 campi, e Impostazioni ›
  Candidature › Email, 7 campi). Nel secondo si possono sbagliare server e porte.

**Gmail non accetta la password normale:** servono la verifica in due passaggi e una «password per le app» di 16
lettere, oltre all'IMAP attivo.

**Correzioni (TDD, server SMTP/IMAP finti con monkeypatch di `smtplib`/`imaplib`, nessun accesso vero nei test):**
1. **Pulizia della password:** si tolgono spazi e a capo prima della verifica e del salvataggio, in entrambi i moduli.
2. **«Verifica» completa:** controlla prima l'invio (SMTP) poi la lettura (IMAP), e dice quale dei due non va.
3. **Messaggi chiari per Gmail:**
   - password normale o sbagliata (535/534, `AUTHENTICATIONFAILED`) → «Gmail vuole una password per le app» con i 3
     passi:
     - attiva la verifica in due passaggi;
     - crea la password su myaccount.google.com/apppasswords;
     - incollala qui;
   - IMAP spento (`[ALERT]` o «IMAP access is disabled») → «Attiva IMAP in Gmail: Impostazioni → Inoltro e POP/IMAP»;
   - pagina delle password per le app non disponibile (account con solo passkey o Protezione avanzata) → spiegarlo;
   - server irraggiungibile, timeout → «Connessione non riuscita: controlla Internet».
   - La password non compare mai nei messaggi né nei log.
4. **Guida nel modulo:** riconosciuto un indirizzo @gmail.com, compare la guida in 3 passi con i link, e il campo dice
   «Password per le app (16 lettere)».
5. **Un solo modulo semplice:** Impostazioni › Candidature › Email usa lo stesso flusso (servizio scelto → email e
   password), con server e porte sotto «Impostazioni manuali»; anticipa una parte di 10.3.
6. **Doppia verifica:** dopo il salvataggio, un «Verifica di nuovo» rifà il controllo dell'account salvato (SMTP + IMAP).

**Verifica:**
- test della pulizia, dei messaggi per ogni codice d'errore e del controllo IMAP fallito con SMTP riuscito;
- E2E del modulo Gmail con la guida;
- prova a mano dell'utente con la sua Gmail. Se fallisce ancora, il nuovo messaggio dice esattamente il motivo.
