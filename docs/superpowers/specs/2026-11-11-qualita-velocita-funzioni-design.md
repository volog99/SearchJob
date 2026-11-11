# Qualità, velocità e funzioni nuove — spec (11/11/2026)

Richiesta: trovare tutti gli errori di codice, di funzione e di grafica, cercare progetti da riusare, migliorare
velocità, fluidità e grafica, e portare SearchJob a un livello alto.

Documenti collegati:
- errori trovati, con sigle e righe: `docs/ottimizzazione/analisi-2026-11-11.md`;
- ricerca di riuso: `docs/riuso/2026-11-11-ricerca-analisi-completa.md`;
- piano a tappe: `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni.md`.

## 1. Scelte dell'utente (11/11/2026)

| Domanda | Scelta |
|---|---|
| Ambito | Tutto, a tappe: sicurezza e privacy, bug, velocità, grafica e accessibilità, funzioni nuove. Una PR per tappa |
| Registrazione di nuovi utenti | Spenta di default, con un interruttore nelle Impostazioni |
| Documenti non riconosciuti sul PC | Come oggi (vanno all'analisi AI), ma con molti più tipi sanitari e d'identità riconosciuti sul PC |
| Funzioni nuove | Ricerca veloce e comandi; affinità in locale; annuncio fantasma e nuove fonti. Niente estensione del browser |

## 2. Correzioni (tappe 1–3)

Si corregge ogni voce S, B, F e A del rapporto. Per ognuna: prima un test che fallisce, poi la correzione minima.
Le decisioni che non sono ovvie dal rapporto:

- **S1 (documenti riservati).** Il comportamento resta quello di oggi. Cambia il riconoscimento sul PC:
  - `documents/data/tipi.yaml` riceve i tipi sanitari più comuni (certificato medico, certificato di malattia, idoneità
    alla mansione, referto, prescrizione, cartella clinica, esenzione ticket, certificato di gravidanza, verbale INAIL,
    certificato vaccinale) e i tipi d'identità che mancano (permesso di soggiorno, tessera sanitaria, codice fiscale);
  - `detect_identity` tollera gli errori dell'OCR (confronto approssimato con `rapidfuzz`, già presente) e guarda anche
    oltre i primi 400 caratteri quando trova due o più segnali d'identità (numero del documento, «rilasciato da»,
    «data di scadenza», comune di rilascio);
  - un test «mai al cloud» per ogni tipo nuovo, con il provider finto (regola 154).
- **S2, S7, S8 (testo esterno).** Un solo helper pubblico in `jobs` che restituisce l'annuncio ripulito e i segnali
  trovati; lo usano lettera, CV su misura, sollecito, colloquio, reputazione e apprendimento delle ricette.
- **S3 (registrazione).** Campo `allow_signup` in `AppSettings` (default `false`, migrazione), rotta `/users/signup`
  che risponde 403 con un messaggio in italiano quando è spento, interruttore in Impostazioni → Sicurezza (solo
  amministratore). La pagina di registrazione mostra «La registrazione è chiusa: chiedi all'amministratore».
  Il primo avvio non cambia: l'amministratore nasce da `initial_data.py`.
- **S4 (cassaforte).** Creazione e chiusura solo per l'amministratore; sblocco per tutti, con ritardo crescente dopo
  ogni tentativo fallito (1, 2, 4… fino a 60 secondi, per utente, in memoria).
- **S13 (token).** La data dell'ultimo cambio password entra nel token; un token più vecchio non vale più.
- **B10 (fedeltà del CV).** Il titolo riscritto deve somigliare a una posizione della scheda o al titolo già presente;
  i numeri nei punti riscritti devono comparire nella voce d'origine. Una violazione si tratta come le altre
  (`agent_errors` e bozza rifiutata).
- **F1, F11 (cache).** Un modulo `lib/queryKeys.ts` con tutte le chiavi e una funzione `refreshProfile(id)`.
  Le chiavi scritte a mano nei componenti spariscono.

## 3. Velocità (tappa 4)

Obiettivi misurabili, verificati con lo script di misura della tappa (stesso ambiente di prova di `scripts/design/`):

| Misura | Oggi | Obiettivo |
|---|---|---|
| JavaScript scaricato alla prima apertura del Pannello | 1,66 MB (525 kB gzip) | sotto 700 kB (230 kB gzip) |
| Richieste al minuto sul Profilo fermo | circa 50 | sotto 5 |
| Richieste al cambio di pagina su dati già letti da meno di 30 s | tutte | nessuna |
| Attesa per pagina nelle fonti JSON-LD | 4 s | 2 s |

Scelte:
- Appunti, Assistente e grafici caricati solo quando servono (`React.lazy`); zod fuori dall'ingresso.
- `staleTime` 30 s e `defaultPreload: "intent"`, solo dopo le correzioni F1, F3, F11 (altrimenti i dati restano vecchi).
- Riletture a intervallo solo mentre un'attività è in corso; la barra in alto ignora le riletture di fondo.
- Ricerca nei campi con attesa di 250 ms e dati precedenti a schermo.
- Elenco annunci: righe memoizzate; virtualizzazione con `@tanstack/react-virtual` sopra le 200 righe.
- SQLite: `synchronous=NORMAL`, `busy_timeout`, `cache_size`, `temp_store=MEMORY`, `PRAGMA optimize` all'avvio.
- Un client HTTP condiviso per i provider AI; indice su `task.updated_at` e pulizia dei task conclusi da più di 30 giorni.
- Fuori ambito: cache persistente nel browser (dati personali in `localStorage`), React Compiler (richiede il cambio del
  plugin di Vite; si rivaluta dopo le misure), GZip (in locale non serve).

## 4. Grafica e accessibilità (tappa 5)

Si correggono le voci G e A del rapporto seguendo `docs/design/guida-stile.md`. Nessuna pagina cambia disposizione,
quindi il mockup non cambia. Le regole di rifinitura che entrano nella guida di stile:
- scheletri con la forma del contenuto, mostrati dopo 200 ms e per almeno 400 ms;
- numeri in colonna con `tabular-nums`;
- passaggi di pagina con `defaultViewTransition`, spenti con `prefers-reduced-motion`.

## 5. Funzioni nuove

### 5.1 Ricerca veloce e comandi (tappa 6)
- **Indice.** Tabelle FTS5 a contenuto esterno su annunci (titolo, azienda, luogo, descrizione), aziende (nome, comune,
  settore) e contatti (nome, azienda, ruolo), con `unicode61 remove_diacritics 2` e trigger di aggiornamento.
  Migrazione in SQL puro con ricostruzione iniziale. Su un database non SQLite la ricerca ripiega su `LIKE`.
- **API.** `GET /profiles/{id}/search?q=…` restituisce al massimo 8 risultati per tipo, ordinati con `bm25`, sempre e
  solo del profilo di chi chiede. Una ricerca vuota o di un solo carattere non interroga il database.
- **Palette.** Ctrl+K (⌘K su Mac) apre la palette (`cmdk`, già installato): pagine, azioni («Avvia ricerca», «Nuovo
  contatto», «Apri gli appunti», «Apri l'assistente») e risultati della ricerca. Un pulsante «Cerca» nell'intestazione
  la apre con il mouse.
- **Scorciatoie.** `g` poi una lettera per le pagine (`g a` Annunci, `g c` Candidature, `g p` Profilo…), `/` per il
  campo di ricerca della pagina, `?` per l'elenco. Si scrivono con un piccolo hook nostro (nessuna libreria in beta),
  non scattano mentre si scrive in un campo, e si spengono dalle Impostazioni.
- Mockup: la palette è un flusso nuovo, quindi entra nel mockup con una tavola.

### 5.2 Affinità in locale (tappa 7)
- **Dipendenze nuove:** `model2vec` (MIT, solo numpy) e `sqlite-vec` (MIT/Apache-2.0). Motivo: affinità e doppioni
  senza consumare token e senza PyTorch. Il modello (`potion-multilingual-128M`) si scarica una sola volta, su richiesta
  dell'utente dalle Impostazioni, e resta in `data/models/`; senza modello la funzione è spenta e nulla si rompe.
- **Cosa fa.**
  1. Vettore di ogni annuncio (titolo, requisiti, descrizione ripulita) e del profilo (titolo, competenze, esperienze,
     mansioni cercate), calcolati sul PC e salvati in una tabella `vec0`.
  2. **Prefiltro:** prima del Valutatore, gli annunci sotto una soglia di somiglianza (impostazione, default spenta
     finché non si è misurata sui dati veri) non consumano token e restano visibili come «poco affini».
  3. **Doppioni:** due annunci della stessa azienda con somiglianza molto alta sono proposti come doppione, in aggiunta
     alle regole di oggi.
  4. **«Annunci simili»** nel dettaglio di un annuncio.
- Nessun testo esce dal PC. Il punteggio AI non cambia: l'affinità locale è un segnale in più, mostrato a parte.
- Mockup: solo un riquadro in più nel dettaglio dell'annuncio, quindi resta nello spec.

### 5.3 Annuncio fantasma e nuove fonti (tappa 8)
- **Annuncio fantasma.** Esiste già (`jobs/staleness.py`: età e ripubblicazioni). Si aggiungono i segnali di
  ghost-post validi in Italia: nessuna data di scadenza, nessun dato strutturato nella pagina, annuncio non più presente
  nella pagina dell'azienda, stesso testo pubblicato in più città. Ogni segnale ha un peso nelle Impostazioni e una
  spiegazione leggibile nel dettaglio. I segnali legati agli USA (SEC, layoffs.fyi) non si portano.
- **Fonti.** Adattatori `arbeitnow`, `remotive`, `remoteok` (API pubbliche senza chiave), spenti di default, con il
  link alla fonte come chiedono i loro termini, filtro Italia/Europa e lingua lato nostro. Himalayas (termini
  contestati) e Careerjet (serve una chiave da editore) restano fuori.
- Segue la checklist «nuova fonte annunci» della skill: fixture ricavate da risposte vere, nessuna rete nei test.

## 6. Regole che valgono per tutte le tappe
- Nessun campo del profilo o delle preferenze diventa obbligatorio; ogni correzione ha il test con il valore vuoto.
- I test non consumano token e non usano la rete.
- Ogni tappa chiude con `scripts/check.sh`, l'aggiornamento di `docs/ottimizzazione/` e di `errori.md`, la PR e l'unione
  a `main`.
