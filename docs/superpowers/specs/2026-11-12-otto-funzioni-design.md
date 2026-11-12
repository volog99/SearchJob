# Otto funzioni: manutenzione, ricerche, confronto, registro, avvio, salva dal sito, aggiornamento, scadenze — spec (12/11/2026)

Scelte dell'utente del 12/11/2026 (tutte le opzioni consigliate). Mockup: si aggiungono all'Anteprima UI solo la barra dei
filtri con le ricerche salvate (Annunci) e la vista Confronto; il resto sono campi o avvisi su pagine già disegnate.

## 1. Scelte dell'utente
| Funzione | Scelta |
|---|---|
| Manutenzione dei dati | **Automatica + pulsanti**: una volta al mese compatta e controlla da sola; la pulizia dei dati vecchi la propone, non la fa senza chiedere |
| Ricerche salvate | **Negli Annunci**: linguette sopra l'elenco con il numero di nuovi dall'ultima visita; anche da Pannello e palette |
| Confronto annunci | **Fino a 3**, dati già presenti gratis; «Chiedi all'AI quale conviene» facoltativo con costo mostrato prima |
| Diario della ricerca | **Si completa il Registro** degli Obblighi (esiste già: PDF/CSV per periodo); nessuna pagina nuova |
| Avvio più rapido | **Tutto l'avvio**, dal doppio clic al Pannello pronto: si misura ogni passo e si salta ciò che non serve |
| Salva da qualunque sito | **Testo della pagina**: il pulsante dei preferiti manda indirizzo, testo e dati strutturati |
| Aggiornamento con un clic | **Avviso in app, aggiorna al riavvio**, con backup e ritorno alla versione di prima se non riesce; sparisce la domanda s/n |
| Annunci in scadenza | **3 giorni, modificabile** nelle impostazioni |

## 2. Comportamento
### 2.1 Annunci in scadenza
- Annunci **salvati** o con candidatura **in bozza** con `expires_at` entro N giorni (impostazione `deadline_days`, 3)
  compaiono in «Da fare oggi»: «Scade tra 2 giorni: <ruolo> – <azienda>», link all'annuncio. Scaduti: non compaiono.
- `deadline_days` vuoto o 0 = funzione spenta; nessun errore se `expires_at` manca o non è una data.

### 2.2 Salva da qualunque sito
- Impostazioni → Generale: riquadro «Salva da qualunque sito» con il pulsante da trascinare nei preferiti (bookmarklet)
  e due righe di istruzioni.
- Il bookmarklet apre `http://localhost:<porta>/importa` in una finestra piccola e le passa con `postMessage` indirizzo,
  titolo, testo visibile (`innerText`, al massimo 60.000 caratteri) e i blocchi `application/ld+json` della pagina. La
  pagina accetta il messaggio solo dalla finestra che l'ha aperta, mostra «Sto leggendo l'annuncio…» e usa l'import che
  esiste (`POST /profiles/{id}/jobs` con `url` e `text`); il JSON-LD `JobPosting` (lettore in `jobs/sources/jsonld.py`)
  dà titolo, azienda, luogo e `validThrough` → `expires_at`. Alla fine: «Salvato in SearchJob» con «Apri» e chiusura.
- L'indirizzo viene dalla porta di `avvia.ps1`; il token è quello automatico (utente unico).

### 2.3 Ricerche salvate (Annunci)
- Barra dei filtri nuova: testo libero, luogo, distanza o tragitto massimo, solo remoto, stipendio minimo, punteggio
  minimo, fonte; si sommano a linguette, mansione e giorni di oggi. Tutti i filtri vivono nell'URL (ricarica e «Indietro»).
- «Salva ricerca» chiede un nome; le ricerche salvate sono linguette sopra l'elenco con il numero di annunci arrivati
  dopo l'ultima apertura di quella ricerca; menu: rinomina, aggiorna con i filtri attuali, elimina.
- Tabella `saved_search` (profilo, nome, filtri JSON, `last_seen_at`, ordine). Il Pannello mostra le prime 3 con i
  nuovi; la palette le apre per nome. Filtri vuoti = tutti gli annunci.

### 2.4 Confronto annunci
- Nell'elenco: casella «Confronta» su ogni riga (al massimo 3; la quarta spiega il limite). Barra in basso
  «Confronta (2)» → vista `/annunci/confronta?ids=…`.
- Colonne affiancate: ruolo, azienda, luogo e tragitto, stipendio, contratto, punteggio e affinità, requisiti che hai e
  che mancano, scadenza, recensioni dell'azienda, stato. La cifra migliore di ogni riga è evidenziata. Sul telefono le
  colonne scorrono di lato con la prima riga fissa.
- «Chiedi all'AI quale conviene»: costo stimato prima (componente `AiCost`), testo pseudonimizzato, risposta con i motivi
  legati ai dati della tabella (nessun fatto inventato: verifica di fedeltà come per le lettere).

### 2.5 Registro completo
- Il Registro degli Obblighi aggiunge: **risposte** delle aziende (eventi della candidatura: rifiuto, invito, richiesta
  di informazioni), **solleciti** inviati, **annunci salvati** (facoltativi, interruttore «Mostra anche gli annunci
  salvati», spento nel PDF per il Centro per l'impiego).
- Raggiungibile anche dalla palette («Registro») e da un link nelle Candidature. Export PDF/CSV come oggi.

### 2.6 Manutenzione dei dati
- Impostazioni → Sistema → «Manutenzione»: spazio occupato (database, file, backup), data dell'ultima manutenzione e
  pulsanti «Controlla e compatta ora», «Pulisci dati vecchi…».
- Ogni mese, da sola (attività periodica che esiste): backup, `PRAGMA quick_check`, `VACUUM`, `PRAGMA optimize`. Se il
  controllo trova un problema: avviso in app con «Ripristina l'ultimo backup buono».
- Pulizia proposta (avviso in app, mai automatica): annunci scartati o scaduti da più di N mesi (impostazione
  `cleanup_months`, 6) senza candidatura, file orfani. La finestra mostra quanti e quanto spazio libera; conferma
  esplicita; prima un backup.

### 2.7 Aggiornamento con un clic
- Il backend controlla ogni 6 ore (e all'avvio) se il ramo remoto è avanti (`git fetch` + `rev-list`); solo se la
  cartella è un clone git. Avviso in app: «C'è una versione nuova di SearchJob» con l'elenco dei titoli dei commit
  nuovi (al massimo 10) e «Aggiorna».
- «Aggiorna»: conferma, poi il server esce con il codice 4. `avvia.ps1` (nel suo ciclo, come il codice 3 di oggi): annota
  il commit attuale, backup di `data/`, `git pull --ff-only`, `uv sync`, build se serve, migrazioni, riavvio. Se un passo
  non riesce: `git reset --hard` al commit annotato, ripristino di `data/` dal backup appena fatto, riavvio con avviso
  «Aggiornamento non riuscito: torno alla versione di prima».
- La domanda s/n all'avvio sparisce; il controllo all'avvio resta solo per far comparire l'avviso.

### 2.8 Avvio più rapido
- `avvia.ps1` scrive in `data/logs/avvio.log` il tempo di ogni passo; la misura iniziale va nello spec del piano.
- Si saltano i passi inutili: `uv sync` e `bun install` solo se il lockfile è cambiato (impronta salvata), controllo di
  Chromium solo dopo un cambio di dipendenze, migrazioni solo se la versione del database non è l'ultima, il `git fetch`
  fuori dal percorso di avvio (lo fa il backend, §2.7). Il browser si apre appena il server risponde.
- Obiettivo: avvio senza modifiche in meno di 5 secondi fino al Pannello pronto (misurato su Windows dall'utente; qui
  i tempi dei singoli passi).

## 3. Riuso (fase 2)
- Progetto: import degli annunci (`api/routes/jobs.py`, `job.import`), lettore JSON-LD (`jobs/sources/jsonld.py`),
  `expires_at` e regole di scadenza (`jobs/rules.py`), «Da fare oggi» (`Dashboard/TodoList.tsx`), filtri e URL degli
  Annunci (`annunci.tsx`, `JobFilters.tsx`), attività periodiche (`core/tasks.register_periodic`), pulizie giornaliere
  (`contacts/cleanup.py`, `actions/service.cleanup`), backup (`core/backup.py`, `setup_env.py backup`), ciclo di riavvio
  con codice d'uscita e ritorno indietro (`avvia.ps1`, `assistant/devmode/rollback`), Registro (`obligations/journal.py`),
  costo AI (`AiCost`), verifica di fedeltà, `scripts/misure.sh`.
- Fuori dal progetto (schemi noti, nessuna dipendenza): SQLite `PRAGMA quick_check`, `VACUUM`, `page_count`/`freelist_count`
  (documentazione SQLite); bookmarklet con `window.open` + `postMessage` (MDN); `JobPosting.validThrough` (schema.org).

## 4. Fuori ambito
- Estensione del browser vera (il bookmarklet basta); aggiornamento senza git (zip); confronto di più di 3 annunci.

## 5. Test
- Backend: scadenze (date mancanti o sbagliate, 0 = spento); import con testo e JSON-LD; ricerche salvate (CRUD, nuovi
  dall'ultima visita, filtri vuoti); Registro con risposte e solleciti; manutenzione (quick_check, vacuum, proposta di
  pulizia senza toccare annunci con candidatura); controllo aggiornamenti con un repository git finto.
- Frontend: unit dei filtri nell'URL e della selezione a 3; E2E di confronto, ricerche salvate, pagina `/importa` con un
  `postMessage` finto, avviso di aggiornamento (risposta finta), sezione Manutenzione.
- `avvia.ps1`: prova del ciclo con codice 4 su un clone di prova (Linux: script equivalente `scripts/aggiorna-prova.sh`).
