# Backend nuovo presupposto dal prototipo (raccolta per lo spec)
- Impostazioni AI: 21 ruoli con provider e modello scelti dall'utente, consigliato da prezzi e benchmark online, catalogo con esclusione dei modelli, chiavi: gestisci (sostituisci, verifica, limite, in uso/riserva) ed elimina con annulla.
- Annunci salvati (preferiti); tendina del CV solo con i salvati.
- Fedeltà ai fatti: ogni dato del CV con la sua fonte e il suo stato (verificato, da confermare, escluso).
- Blocco 1: parole da escludere, note per azienda, esclusione di un'azienda, cronologia e note dei contatti, bozze email, origine di ogni dato del profilo collegata al documento.
- Impostazioni (blocco Impostazioni): registro delle modifiche con Annulla per voce ed esportazione/importazione; formato date, pagina iniziale, avvio con Windows, conferma alla chiusura; profilo attivo; frequenza e limite per fonte, soglie di errore, "Riprova adesso"; pesi delle preferenze morbide e adattamento dagli scarti; notifiche per evento e su Windows; sessioni aperte e registro degli accessi; blocco automatico della cassaforte; backup automatico; esportazione di tutti i dati; cancellazione dei soli dati di ricerca; "Aggiungi chiave" con verifica.

## Variante F (05/12/2026): cosa c'è già e cosa è nuovo

Ogni voce separa **c'è già** (file e funzioni esistenti, verificati con `grep`) da **nuovo** (da progettare nello spec).

### Nuova ricerca: costruttore a gruppi
- **C'è già:**
  - 9 filtri delle ricerche salvate in `api/routes/saved_searches.py`: q, luogo, minuti, remoto, ral, punteggio,
    fonte, mansione, giorni. Gemelli in `jobs/saved_filters.py` e `frontend/src/lib/jobFilters.ts`.
  - `SearchQuery` in `jobs/sources/base.py`: roles, zone, radius_km, keywords.
  - Regole dello spec §6.5:
    - un campo vuoto non mette limiti;
    - se mancano i ruoli, valgono quelli del profilo;
    - le esclusioni rigide sono solo ruoli, settori, aziende e patenti o titoli mancanti; il resto pesa solo sul
      punteggio;
    - con 0 risultati si consiglia quale filtro allargare.
- **Filtri passati oggi alle API delle fonti:**
  - Adzuna: what, where, distance, `max_days_old=30`;
  - Jooble: keywords, location, radius;
  - EURES: keywords e codici di luogo;
  - Indeed: what e location.

  Si possono aggiungere senza toccare gli interni delle fonti: l'età massima per Adzuna (oggi fissa a 30) e il raggio
  per Jooble dal campo «Dove».
- **Filtri solo locali**, applicati dopo la raccolta su `JobPosting` e sul profilo:
  - parole da includere ed escludere;
  - settore, esperienza e titolo di studio;
  - minuti di tragitto e mezzo, zone e lavoro da remoto;
  - tipo di contratto, orario, turni, notte e weekend;
  - RAL minima e benefit;
  - dimensione e tipo di azienda, aziende escluse;
  - patenti e auto, lingue, categorie protette (L. 68/99);
  - fonti, età e lingua dell'annuncio;
  - doppioni e annunci già visti;
  - punteggio minimo.
- **Nuovo:**
  - stima «≈ N annunci» sui dati già raccolti;
  - per ogni ricerca salvata: nome, frequenza, avviso dei nuovi e Duplica;
  - per ogni riga: conteggio dei nuovi e ultima esecuzione.

### Editor del CV a tre colonne
- **C'è già:**
  - in `cv/`: ats.py, ats_pdf.py, docx.py, render.py, tailor.py, fidelity.py, keywords.py (al massimo 5 parole
    chiave), quality.py, enrich.py, translate.py, privacy_clause.py, refresh.py;
  - `cv/settings.py` `CvSettings`: order, hidden, highlight, photo, confirmed, più `SECTION_ORDER`;
  - modelli europass, moderno, ats, lettera.
- **Nuovo:**
  - sezioni progetti, volontariato, pubblicazioni, interessi e referenze, patenti separate, sezioni personalizzate;
  - livelli QCER;
  - azioni AI per campo, con prima e dopo;
  - modello «Stampa elegante» a due colonne, con colore e carattere;
  - lunghezza di 1 o 2 pagine;
  - esportazione TXT;
  - Duplica ed Elimina delle versioni;
  - ottimizzazione ATS con un clic.

### Profilo: elimina un documento
- **C'è già:**
  - `DELETE /documents/{id}?keep_data=` in `api/routes/documents.py`;
  - `documents/manage.py` `delete_document(keep_data)`: pulisce scheda, proposte, attività e CV generati;
  - `DocumentInUse` (409).
- **Nuovo:**
  - Annulla, cioè una cancellazione morbida con scadenza;
  - in anteprima, il conteggio dei dati che resterebbero senza fonte.

### Apprendimento di un sito
- **C'è già:**
  - `jobs/recipe_learn.py`: una chiamata AI per sito, `NeedsCostConfirmation`, `_pick_render` (http o browser);
  - `site_survey.py`, `recipe.py`, `recipe_repair.py`, `sources/recipe_page.py`, `find_sources.py`;
  - rotte per fonti, scoperta, aggiunta a mano e nuovo apprendimento;
  - `webpolicy.py` per robots.txt;
  - Playwright in `render.py`;
  - cassaforte locale `core/vault.py` e `api/routes/vault.py`.
- **Nuovo:**
  - eventi in tempo reale: pagina visitata, riquadri trovati, righe estratte, immagini della pagina;
  - stato «in pausa» con domanda e risposta;
  - notifica e numero su Fonti;
  - stato della sessione per sito (cookie e storage, cifrati sul PC), riusato dopo il primo accesso;
  - passi di accesso e scelta dei cookie salvati nella ricetta;
  - credenziali solo nella cassaforte, mai verso un'AI cloud;
  - CAPTCHA mai risolti da soli: pausa, avviso e contatore degli ultimi 30 giorni;
  - «Rifai accesso» e «Dimentica credenziali».

### Lettura animata dei documenti caricati
- **C'è già:**
  - `documents/ingest.py`: fasi e avanzamento in `doc.phase` e `doc.progress`, letti a intervalli da
    `api/routes/documents.py`;
  - `documents/readers/` per PDF, Office e immagini;
  - `ocr.py`: Tesseract con `image_to_data`, che dà già le posizioni delle parole (oggi scartate);
  - `preprocess.py`: `straighten_photo`, `deskew`, ombre;
  - `classify.py`: tipo dal testo e `find_expiry`;
  - `identity.py` e `mrz/`: identità letta solo sul PC;
  - `pairing.py` per fronte e retro; `merge.py` per più foto in un solo PDF;
  - `vision.py`: Lettore di foto quando l'OCR non basta;
  - `profiles/proposals.py` e `auto_accept.py`;
  - `Certificate` in `profiles/sheet.py`: name, date, issuer.
- **Nuovo:**
  - tenere le posizioni del testo (parole del PDF, riquadri dell'OCR) e abbinare ogni dato alla sua posizione, così
    fonte e destinazione si accendono insieme;
  - mostrare l'immagine della pagina resa, anche raddrizzata;
  - eventi per pagina e per campo, invece del solo `progress`;
  - per gli attestati anche durata, esito, numero e scadenza;
  - per i documenti generici, proposte «Dove li metto?» (per la busta paga gli importi restano esclusi);
  - per un documento illeggibile, messaggio con la percentuale letta e i consigli per una foto migliore.

### Le altre attese con lo stesso movimento
- **C'è già:**
  - avanzamento delle attività in `api/routes/tasks.py` (`progress`);
  - punteggio e motivi in `jobs/score.py`;
  - parole chiave e adattamento in `cv/keywords.py` e `cv/tailor.py`;
  - controlli ATS in `cv/ats.py`.
- **Nuovo:**
  - durante una ricerca, eventi per fonte: risposta, numero di annunci, errore e nuovo tentativo;
  - per la valutazione, i motivi in ordine;
  - per l'adattamento, l'abbinamento tra la parola dell'annuncio e la riga del profilo che la prova;
  - per l'invio, le fasi: CV, lettera, allegati, email pronta.

## Correzioni della critica utente (05/12/2026): cosa c'è già e cosa è nuovo
Numeri tra parentesi = righe di `CRITICA-UTENTE.md`. «c'è già» verificato con `grep` in `backend/searchjob/` il
05/12/2026 (blocco C, voce C87). Tutto il «nuovo» da confermare nello spec prima di scrivere codice.

- **Canale di candidatura per annuncio (#20, #21, #22):**
  - c'è già: canale letto dall'annuncio (`apply_channel` del Valutatore, `applications/quick_apply.py`);
    assistente ATS con Playwright che compila, si ferma sulle domande nuove e sui CAPTCHA e salva le schermate
    cifrate (`applications/forms/run.py`, `forms/agent.py`, `forms/fields.py`); controllo IMAP degli invii
    (`applications/mail_check.py`);
  - nuovo: stato «Da inviare» e modalità di invio della scelta 5 (vedi «Blocco C» sotto).
- **Copia salvata dell'annuncio (#25):** nuovo: testo e PDF alla candidatura, con la data, consultabili anche
  quando l'annuncio sparisce.
- **Scheda del colloquio (#24, §8.5):** c'è già: scheda e file `.ics` (`applications/interview.py`,
  `applications/ics.py`), storie STAR+R (`applications/stories.py`, `profiles/stories.py`); nuovo: punti da
  chiarire confrontati con le Preferenze ed esito salvato nella candidatura.
- **Offerta (#26, #27):** c'è già: tabella delle offerte e bozze di trattativa (`offers/service.py`,
  `offers/negotiate.py`); nuovo: estrazione dei dati dall'email, lordo stimato con un calcolatore vero, minimi dei
  CCNL solo da tabelle ufficiali.
- **Riepilogo settimanale e Risultati (#40, #41, #47):** c'è già: riepilogo (`applications/summary.py`,
  `insights/weekly.py`) e statistiche (`insights/stats.py`); nuovo: archivio delle settimane e «dall'ultima volta»
  in cima al Pannello.
- **«Da sistemare» (#42, #43):** nuovo: un solo elenco calcolato da fonti in errore, chiavi rifiutate, fatti da
  confermare, bozze bloccate, errori degli agenti e connettori fermi; ogni voce con la sua azione.
- **Segnali di truffa (#50, spec §7.4):** c'è già (`jobs/scam.py`, campo `scam_flags`); nuovo: conferma prima di
  candidarsi.
- **Tragitti (#11, #9, #10):** c'è già: OSRM su FOSSGIS con profili auto, bici e piedi, solo centri dei comuni
  verso il server, cache, server proprio configurabile (`commute/routing.py`, `routing_url`). Nuovo: vedi «Blocco C».
- **Anni di esperienza deterministici (#18):** c'è già (`cv/fidelity.experience_years`).
- **Documenti d'identità (#36):** c'è già in parte (`privacy/identity_fields.py`, `privacy/consent_tokens.py`);
  nuovo: registro delle conferme con «testo / testo e immagine» (C91).
- **Cassaforte chiusa (#45):** vedi «Blocco C», scelta 1.
- **Ricerca in Ctrl K (#39):** c'è già: indice FTS5 (`quicksearch/index.py`, migrazione 0086); nuovo: date in
  parole («ottobre», «un mese fa»).
- **Primo avvio (#1–#4):** vedi «Blocco C», C8.
- **Spontanee (#48):** c'è già: tetto al giorno, blocco di 6 mesi, raggio e sollecito (`companies/exclusions.py`,
  `settings/models.py`: `spont_daily_cap`, `spont_recontact_months`); nuovo: tetto predefinito da 15 a 5.
- **Fonti (#13, #49):** c'è già: frequenza e limite per fonte (`api/routes/sources_limits.py`); nuovo: un solo
  conteggio delle fonti; InfoJobs Italia ha chiuso a fine 2025 (C92): va tolto da spec, documenti e testi del
  codice (`applications/forms/run.py:2`, `jobs/dedup.py`, `email_alert.py`), con una verifica dell'elenco dei
  portali ogni 6 mesi.

## Blocco C, fattibilità e scelte dell'utente (05/12/2026)
Voci `C<n>` di `CRITICA-AGENTI.md` e scelte `S<n>` della sezione «Scelte dell'utente».

- **Chiavi separate dalla cassaforte (C6, scelta 1):**
  - c'è già: chiave della cassaforte protetta con DPAPI e apertura all'avvio (`core/keyguard.py`); conteggio
    delle richieste per chiave (`core/keys.record_use`, `KeyUsage`);
  - nuovo: chiavi delle fonti (Adzuna, Jooble) e dei provider AI e la tabella dei segnaposto (`PiiMap`) in un
    livello a parte, sbloccato da DPAPI all'avvio, che il blocco automatico non chiude; `ai/runner.py` e
    `core/keys.get_key` leggono da lì e non alzano più `VaultLocked`; password dei portali e documenti d'identità
    restano nella cassaforte che si chiude. Al primo avvio nessuna password: la cassaforte si crea al primo dato
    che la richiede.
- **Primo avvio senza AI (C8):** lettura deterministica del CV (Europass e LinkedIn con `profiles/imports/`,
  regole per contatti, date, patenti), poi la scelta dell'AI; con «Lo faccio dopo» la prima ricerca raccoglie e
  filtra senza punteggi, ordinata per data e distanza.
- **«Rendi più concreto» (C35):** il ruolo `rafforza_cv` chiede il dato all'utente e scrive solo con la risposta,
  salvata come fonte «risposta tua»; nessuna proposta con numeri (resta il blocco di `cv/fidelity.check_fidelity`).
- **Distanza nel punteggio (C37):** il motivo parla della sede rispetto al centro del comune, mai di dove abita
  l'utente; se l'annuncio chiede la residenza entro N km, il motivo resta una domanda da chiarire.
- **Tragitti (C38, scelta 8):** solo auto, bici e piedi; togliere la stima dei mezzi pubblici «dai km in auto» di
  `commute/routing.py` e scrivere «mezzi pubblici: non ancora»; l'indirizzo resta sul PC, verso OSRM solo il centro
  del comune (già così).
- **Indeed come eccezione (C39, scelta 7):** data dell'accettazione salvata con la fonte, etichetta e Spegni;
  la regola «rispetta i termini» conta le eccezioni.
- **Spesa AI (C40, C41, scelta 9):** c'è già: tetto per collegamento (`monthly_budget_eur`) e tetto delle chiamate
  automatiche (`auto_ai_monthly_cap_eur`, 2 €); nuovo: stima del mese con l'uso tipico per ruolo, la stessa per
  budget e ripartizione; al tetto si passa al modello sul PC solo se c'è, altrimenti ci si ferma e lo si dice.
- **Funzioni tornate (C42, scelta 4):** c'è già: confronto (`api/routes/job_compare.py`, ruolo «Consigliere del
  confronto»), spontanee (`companies/`, `spont_mode`), agenzie (`jobs/data/agencies.yaml`, 7), storie
  (`api/routes/stories.py`), ruoli vicini e LinkedIn (`api/routes/career.py`), corsi (`api/routes/courses.py`);
  nuovo: niente, solo l'interfaccia.
- **Invio automatico (C43, scelta 5):** c'è già: tetto al giorno e punteggio minimo (`daily_apply_cap`,
  `min_apply_score`), riconoscimento dei CAPTCHA (`forms/agent.py`), aziende escluse (`companies/exclusions.py`),
  `spont_mode` C; nuovo: modalità «Da solo / Dopo il mio ok / A mano» per tutte le candidature, predefinita
  «Da solo» con tetto 3 al giorno e minimo 75; avviso dopo ogni invio; email in uscita dopo 10 minuti con Annulla;
  ritiro sui portali solo dove il sito lo permette; stop e domanda su CAPTCHA, dati da confermare, documenti
  d'identità, domande nuove; candidatura rapida LinkedIn e Indeed come eccezione accettata con rischio di blocco.
- **Esperimenti A/B (C44, scelta 6):** c'è già (`insights/experiments.py`, `experiments_enabled`); nuovo: valore
  predefinito da `True` a `False`.
- **Conteggi coerenti (C88):** «Tutti» e «Sopra la soglia» calcolati dal database con la soglia corrente.
- **Stati dello spec §12 (C90):** nessuna AI disponibile, tetto raggiunto, modello sul PC assente o memoria
  scarsa, posta scollegata: ognuno con striscia e voce in «Da sistemare».
- **Registro degli invii al cloud (C91):** colonne `pii_count` (segnaposto sostituiti) e `subject` (annuncio o
  documento) in `AiCall`, e «testo / testo e immagine» nel registro delle conferme.
- **Adzuna (C118):** c'è già il contatore mensile (`core/keys.record_use` chiamato da `jobs/sources/adzuna.py`);
  il limite del piano gratuito non è verificato: finché non lo è, si mostra solo il conteggio del mese.
- **Fonti remote (C117, scelta 12):** sempre accese; nuovo: motivo dello scarto per fonte («lavori da fare al
  computer, le tue mansioni sono in sede») nel riepilogo della fonte.
- **Salvataggio automatico (scelta 13):** campi delle chiavi e del CV salvati a ogni modifica, con l'ultima
  modifica annullabile.

## Blocco B, usabilità (05/12/2026)
Cosa c'è già e cosa serve di nuovo per le correzioni di usabilità.

- **Ferma o rimanda la ricerca (C126):** nuovo. Oggi le ricerche non si annullano (`api/routes/tasks.py` ha solo
  `retry`): servono «ferma» (tiene gli annunci già valutati) e «rimanda di un'ora», con Annulla.
- **Storico delle mie azioni con Annulla (C127, C23, C27, C73, C103):** nuovo. `api/routes/actions.py` registra
  le chiamate per le indagini dell'Assistente, non le azioni dell'utente con il loro inverso. Serve un registro
  per profilo (azione, ora, come annullarla) letto dalla barra di stato e da Ctrl K.
- **Riconoscere da solo l'accesso riuscito e il CAPTCHA risolto (C2):** nuovo. L'apprendimento apre la finestra
  del browser controllato sulla pagina di accesso e riprende quando la pagina cambia (selettore dell'area
  riservata o URL); «Ho fatto l'accesso» resta come riserva. I CAPTCHA restano dell'utente.
- **Modifica del Profilo sul posto (C125):** c'è già: `PUT /profiles/{id}/contacts`
  (`api/routes/profile_data.py`) e `PUT /profiles/{id}/sheet/{section}/items/{index}` (`api/routes/sheet_items.py`).
  Nuovo solo il segno «inserito a mano» sul campo cambiato e l'Annulla dell'ultima modifica.
- **Modifica di un utente in Admin con salvataggio automatico:** c'è già `PATCH /users/{user_id}`
  (`api/routes/users.py`); nuovo solo l'Annulla dell'ultima modifica.
- **Tetti di spesa controllati (C18):** il tetto per provider c'è già (scelta 9); nuovo il controllo «sotto la
  spesa del mese» con conferma in riga e il totale dei tetti nella barra di stato calcolato dalle chiavi.
- **Ctrl K con sezioni e sinonimi (C26):** l'indice c'è già (`quicksearch/index.py`, FTS5); nuovo indicizzare le
  sezioni di Impostazioni e Profilo con sinonimi (budget, spesa, documento, carica, indirizzo) e le pagine recenti.
- **Candidatura segnata come inviata (C23):** nuovo lo stato «inviata (segnata da te)» finché il controllo IMAP
  (`mail_check.py`, c'è già) non trova la conferma; contatori e badge dallo stesso conteggio.
- **Ordine «Migliori vicino a casa» (C24):** nuovo il criterio dichiarato: punteggio meno 1 punto per ogni minuto
  di tragitto oltre i 15, mostrato accanto al punteggio.

## Blocco D, utente e funzioni mancanti (05/12/2026)
- **Inserimento manuale (C4, scelta 3):** c'è già l'annuncio incollato come link o testo con valutazione
  (`jobs/manual.py`, `import_manual`) e la lettura di immagini (`read_scan` dei documenti). Nuovi: la foto di un
  annuncio caricata dall'utente (stessa lettura animata, poi `import_manual` sul testo letto); la «candidatura fatta
  fuori» con canale (passaparola, agenzia, di persona, telefono, email, sito: `Application.channel` oggi vale
  email/modulo) e data; gli annunci aggiunti a mano nel Registro (`obligations/journal.py` legge già candidature,
  annunci salvati e corsi); il segnalibro «Aggiungi a SearchJob»: endpoint locale che riceve indirizzo e testo dalla
  pagina del browser, con un token e il controllo dell'origine.
- **Dove vuoi lavorare (C31):** c'è già `Preferences.work_modes` (`profiles/preferences.py`); nuovo che il punteggio
  lo usi (criterio «Dove si lavora», 8 punti) e i giorni in ufficio al massimo per l'ibrido.
- **Remoto ed estero (C32):** nuovi in `Preferences`: differenza di fuso massima, paesi dell'azienda, dove si può
  lavorare in regola, tipi di assunzione (dipendente in Italia, azienda estera o EOR, B2B), soglia della partita IVA;
  nelle fonti remote il conteggio degli scarti per motivo (lavoro al computer, solo USA, fuso).
- **Avvisi via email (C34):** c'è già il riconoscimento di LinkedIn, Indeed, Subito, Jobrapido e delle agenzie
  (`jobs/sources/email_alert.py`); nuova solo la guida in 3 passi e la fonte mostrata come «LinkedIn via email».
- **Unità dello stipendio (C83):** c'è già `salary_unit` (netto al mese o RAL) e `rules.monthly_net`; nuovi la valuta
  e la conversione al cambio del giorno con la data.
- **Livello e contratti (C84):** nuovi il livello (junior, intermedio, senior) con il criterio «Livello diverso»,
  «Tirocinio» e «Graduate program» tra i contratti delle Preferenze.
- **Tipo di colloquio (C85):** c'è già la scheda (`applications/interview.py`); nuovi il tipo (risorse umane, tecnico,
  in inglese, di gruppo) con domande e simulazione per tipo e lingua.
- **Reputazione e «Chi conosco qui» (C86, C122):** i link alle recensioni sono solo indirizzi di ricerca costruiti
  dall'interfaccia; nuovo l'import del CSV delle connessioni LinkedIn (resta sul PC, mai all'AI) abbinato per azienda.
- **Agenzie (C119):** c'è già l'elenco (`jobs/data/agencies.yaml`) e `agencies_excluded`; nuovi iscrizione, referente,
  richiamo ogni 2 settimane (scadenza nei Contatti) e missioni sull'azienda di tipo agenzia.
- **Moduli online (C120):** c'è già l'agente generico (`applications/forms/agent.py`) e il riconoscimento dei sistemi
  (`jobs/sources/ats/detect.py`); nuove le mappe dei campi per InRecruiting, Greenhouse, Lever, SmartRecruiters,
  Workday e Zucchetti.
- **Limite d'età (C121):** nuovo il riconoscimento di «massimo N anni» nel testo, come riga del «Perché».
- **Fascia di mercato (C124):** nuova l'aggregazione degli stipendi degli annunci già raccolti (mansione, raggio, 60
  giorni); c'è già la lettura degli importi (`jobs/manual.parse_salary_it`, `rules.monthly_net`).
- **Primo avvio, AI consigliata (C33):** nuova la lettura della memoria del PC (senza dipendenze: API di sistema) per
  consigliare una via.
- **Profilo › Suggerimenti:** ci sono già `cv/quality.py` (Suggestion: date, buchi), `jobs/learning.py`
  (`recurring_gaps`: lacune → corsi) e `api/routes/courses.py` (ricerca solo al clic, «seguito» nel Registro,
  riassunto con l'AI). Nuovi: un endpoint che riunisce requisiti mancanti degli annunci salvati e scartati,
  attestati e patenti chiesti, controlli del CV, con il peso preso dai criteri del punteggio; «Non mi interessa»
  ricordato per profilo.
