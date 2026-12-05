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

## Correzioni della critica utente (05/12/2026): backend nuovo
Numeri tra parentesi = righe di `CRITICA-UTENTE.md`. Tutto da confermare nello spec prima di scrivere codice.

- **Canale di candidatura per annuncio (#20, #21, #22):**
  - il canale (email, modulo ATS, portale, InPA) si ricava dall'annuncio e si salva con la candidatura;
  - assistente ATS con Playwright: apre il modulo, compila dal Profilo e dalla Banca risposte, si ferma sulle
    domande nuove e davanti a «Invia», con una schermata per passo; CAPTCHA all'utente; credenziali solo dalla
    cassaforte locale;
  - stato «Da inviare» finché l'utente non conferma; poi controllo IMAP della cartella Inviati.
- **Copia salvata dell'annuncio (#25):** testo e PDF alla candidatura, con la data, consultabili anche quando
  l'annuncio sparisce.
- **Scheda del colloquio (#24, §8.5):** domande probabili con risposta dalla Banca e fonte, domande da fare, punti
  da chiarire confrontati con le Preferenze, simulazione, esito salvato nella candidatura, file `.ics`.
- **Offerta (#26, #27):** estrazione dei dati dell'offerta dall'email (contratto, CCNL e livello, netto,
  mensilità, prova, inizio), confronto con gli annunci in corso, lordo stimato dal netto (oggi una stima
  semplice; serve un calcolatore vero), bozze di risposta. I minimi dei CCNL solo da tabelle ufficiali.
- **Riepilogo settimanale e Risultati (#40, #41, #47):** archivio delle settimane, «dall'ultima volta» in cima al
  Pannello, imbuto e risposte per canale, fonte, tipo di CV e lettera, con l'avviso dei pochi dati.
- **«Da sistemare» (#42, #43):** un solo elenco calcolato da fonti in errore, chiavi rifiutate, fatti da
  confermare, bozze bloccate dalla verifica di fedeltà, errori degli agenti e connettori fermi; ogni voce con la
  sua azione.
- **Segnali di truffa (#50, spec §7.4):** motivi per annuncio e conferma prima di candidarsi.
- **Tragitti da casa (#11, #9, #10):** indirizzo facoltativo nel Profilo (resta sul PC); senza indirizzo si usa il
  centro della zona; minuti e mezzo per annuncio; ordinamento «migliori vicino»; per la mappa con le linee dei
  mezzi servono dati GTFS.
- **Anni di esperienza deterministici (#18):** calcolati dalle date delle esperienze del Profilo, per mansione;
  l'AI li cita e non li scrive.
- **Documenti d'identità (#36):** elaborazione in locale come scelta predefinita; al cloud solo dopo una conferma
  che si ripete ogni volta, documento per documento; registro delle conferme.
- **Cassaforte chiusa (#45):** l'app resta leggibile; la password si chiede solo per inviare, per le chiavi e per i
  documenti.
- **Ricerca in Ctrl K (#39):** indice su comune, mansione, persona e date, con parole come «ottobre» e
  «un mese fa».
- **Primo avvio (#1–#4):** lettura del CV come primo passo, proposte da confermare, prima ricerca avviata da sola
  alla fine, lista «Per cominciare».
- **Spontanee (#48):** limite di 5 al giorno e blocco di 6 mesi per azienda, controllati nel backend.
- **Fonti (#13, #49):** un solo conteggio delle fonti dal backend; InfoJobs Italia ha chiuso a fine 2025: va tolto
  anche da spec e documenti delle fonti, con una verifica dell'elenco dei portali ogni 6 mesi.
