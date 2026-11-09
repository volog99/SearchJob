# Retrospettiva token — Fase 2

Misura come nella Fase 1. I token esatti si vedono solo per i subagenti. Per il lavoro diretto valgono
indicatori indiretti:
- chiamate agli strumenti;
- tentativi ripetuti;
- esecuzioni complete;
- output lunghi.

## Milestone A — Fondamenta delle fonti (Task 1–6)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 1 Debito Fase 1 | circa 12 chiamate, 0 subagenti | Un test scritto con `is_unlocked()` invece della proprietà; 2 test esistenti da aggiornare (scritture AI ora solo per l'amministratore) |
| 2 Fonti e `RawJob` | circa 12 chiamate | Migrazione autogenerata con FK senza nome (corretta subito grazie alla regola della Fase 1) |
| 3 IMAP e avvisi email | circa 12 chiamate | Codice scritto prima dei test: compensato con 3 mutazioni, tutte rilevate |
| 4 JSON-LD | circa 6 chiamate | Nessuno |
| 5 Adzuna e Jooble | circa 8 chiamate | I test con `fetch_source` richiedevano un profilo reale (vincolo FK) |
| 6 Deduplica | circa 8 chiamate | 1 correzione della priorità della chiave canonica |
| Chiusura milestone | circa 12 chiamate | `check.sh` fallito subito: gli E2E richiedevano il backend avviato a mano (1 esecuzione persa da circa 1 minuto) |

**Revisione leggera della milestone:** ha trovato 1 problema importante. Una fonte email poteva indicare
l'account email di un altro utente e leggerne la casella. È stato corretto con un test rosso→verde
(`test_other_users_mail_account_not_used`).

### Ottimizzazioni applicate
1. `scripts/check.sh` avvia e ferma da solo il backend su :8000 se non risponde. Niente più esecuzioni E2E
   perse o avvii manuali.
2. Nella skill `searchjob-dev`:
   - checklist "nuova fonte annunci" con i passi esatti (`SourceKind`, `_register_builtin`, `html_text`,
     `search_terms`, `limiter.wait`, `respx`);
   - ricetta per le migrazioni (FK con nome, `server_default`, up→down→up, `alembic check`).
3. Helper condivisi in `jobs/sources/base.py` (`html_text`, `search_terms`) e `fetch_source` in
   `jobs/sources/__init__.py`, così i prossimi adattatori (ATS, Task 7) non ripetono codice.
4. Regola confermata: la revisione leggera a fine milestone vale il costo, perché ha trovato un problema di
   sicurezza tra utenti.

## Milestone B — Ricerca e punteggio (Task 7–9)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 7 Scanner ATS | circa 8 chiamate | Lettura dei provider di career-ops limitata a grep su endpoint e campi (file da 200–400 righe non letti interi); lint `ARG001` sul parametro non usato |
| 8 Valutatore a lotti | circa 12 chiamate | 2 giri sul test del livello forzato: il DB dei test condiviso conteneva altri provider e un modello fisso lasciato da altri test |
| 9 Pipeline di ricerca | circa 10 chiamate | 1 bug trovato dai test: i commit intermedi facevano scadere `SearchRun` e gli errori in memoria andavano persi (risolto con contatori locali) |
| Chiusura milestone | circa 6 chiamate | `check.sh` verde al primo colpo (il backend parte da solo) |

**Revisione leggera:** ha trovato 1 problema importante. Il testo degli annunci raccolti andava all'AI
senza `sanitize_external` (caratteri invisibili e istruzioni nascoste), a differenza dell'import manuale.
Corretto con un test rosso→verde (`test_external_text_sanitized_before_ai`). Aggiunto anche il limitatore
di ritmo per il controllo dei link.

### Ottimizzazioni applicate
1. Nella checklist dei ruoli AI della skill `searchjob-dev`:
   - `level: economico` per i ruoli chiamati in massa;
   - `sanitize_external` obbligatorio sul testo esterno.
2. Regola per i test sul DB condiviso: non dare per scontato lo stato globale (provider, impostazioni dei
   ruoli). Si calcola l'atteso dallo stato reale, oppure si pulisce solo ciò che serve.
3. Token AI della ricerca:
   - lotti da 10 con id brevi e descrizione tagliata a 1.500 caratteri;
   - esclusioni locali prima dell'AI;
   - controllo dei link solo per gli avvisi email;
   - analisi approfondita una sola volta per annuncio.

## Milestone C — Scoperta fonti (Task 10–12)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 10 Ricerca web | circa 5 chiamate | Nessuno; chiave Tavily aggiunta all'API delle chiavi esistente invece di una nuova |
| 11 ESCO | circa 8 chiamate | Lint `ARG001` sulle fixture usate solo per l'effetto (risolto con `usefixtures`) |
| 12 Scoperta fonti | circa 10 chiamate | Test lento (4 s): `limiter` importato per nome ignorava il monkeypatch, quindi attese reali |
| Chiusura milestone | circa 6 chiamate | Test di sicurezza verde già prima della correzione (client finto con 404): rafforzato e verificato con una mutazione |

**Revisione leggera:**
- Da correggere:
  - la scoperta poteva leggere indirizzi locali o privati presi dai risultati web;
  - il worker avrebbe lanciato la scoperta, con ricerche web reali, per ogni profilo appena creato,
    compresi quelli vuoti e quelli degli E2E.
- Correzioni:
  - blocco degli indirizzi privati;
  - scoperta solo per i profili con ruoli;
  - primo giro della pianificazione dopo un minuto;
  - `SCHEDULE_SEARCH=false` negli E2E.

### Ottimizzazioni applicate
1. Regola sui test:
   - un monkeypatch su una variabile di modulo funziona solo se chi la usa la legge come
     `modulo.variabile`; quindi niente `from x import limiter`;
   - un test di sicurezza va verificato con una mutazione, perché può essere verde per il motivo sbagliato.
2. Fixture autouse `_no_real_web` in `conftest.py`: nessun test fa ricerche web reali.
3. Token AI della scoperta:
   - il Cacciatore è chiamato solo per le pagine senza ATS né JSON-LD, al massimo 10 volte per scoperta;
   - riceve al massimo 6.000 caratteri di testo ripulito;
   - livello `economico`.

## Milestone D — Qualità e interfaccia (Task 13–16)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 13 Anti-truffa | circa 4 chiamate | Nessuno; `oferta-signals` di career-ops non letti per intero (sono in gran parte specifici degli USA) |
| 14 Scarti e lacune | circa 12 chiamate | 2 test rotti nella suite completa: cache ESCO lasciata da un altro test e un vecchio test con motivo libero |
| 15 Interfaccia | circa 12 chiamate | Client rigenerato una volta sola; E2E verdi al primo giro; un solo `check.sh` (62 E2E) |
| 16 Chiusura | circa 10 chiamate più il revisore | La prova reale via API ha trovato 1 bug (date senza fuso → `StatementError`) e 2 problemi (annunci senza punteggio mai riprovati, errori AI lunghissimi) che i test non coprivano |

## Riepilogo della fase

- **Subagenti:** uno solo, il revisore finale; nessun subagente per i task (metodo Diretto).
- **Chiamate:** circa 190 in totale.
- **`check.sh` completo:** 6 esecuzioni (una per milestone più le verifiche); 1 persa in A (backend non
  avviato).
- **Bug trovati dalla revisione leggera e dalla prova reale** (prima della revisione finale):
  - 2 problemi di sicurezza: casella email di un altro utente; indirizzi privati nella scoperta;
  - 1 di privacy: testo esterno non ripulito;
  - 3 funzionali: date senza fuso, annunci senza punteggio, pianificazione su profili vuoti.

### Ottimizzazioni per la Fase 3
1. **La prova reale via API va fatta prima, a fine milestone B, non solo a fine fase.** È costata poco
   (2 chiamate) e ha trovato bug che 300 test con dati finti non vedevano: date «naive», messaggi lunghi.
   Va nella skill `searchjob-dev`.
2. **Test con dati «sporchi» del mondo reale:** date senza fuso orario, campi in più, liste vuote,
   errori lunghi. Le fixture devono includerli.
3. **Lo stato globale nei test** (cache con `lru_cache`, DB condiviso, registri) va pulito dal fixture
   che lo crea, con `yield` e teardown.

## Revisione finale (subagente Opus: circa 205k token, 48 chiamate)
Esito:
- 2 problemi critici:
  - la ricerca si bloccava per sempre dopo un riavvio;
  - annunci JSON-LD della stessa azienda venivano fusi;
- 10 importanti:
  - deduplica lenta;
  - IMAP senza timeout;
  - richieste automatiche a LinkedIn e Indeed;
  - ID degli annunci persi nella query degli avvisi;
  - unità degli stipendi mescolate;
  - annunci dei siti aziendali segnalati come «anonimi»;
  - scoperta fonti senza prova di estrazione;
  - fonte JSON-LD che ignorava il proprio URL;
  - InRecruiting senza robots.txt;
  - proxy cloud su localhost trattato come locale;
- tutti corretti in un solo passaggio, con 14 test rosso→verde (`tests/jobs/test_phase2_review_fixes.py`);
- costo giustificato: almeno 4 di questi avrebbero rotto l'uso reale.

Nuovi errori e regole in `docs/ottimizzazione/errori.md` (n. 17–23).

### Rinviati alla Fase 3 (minori)
- Chiavi Adzuna: un salvataggio parziale cancella la chiave; agli utenti normali compare il modulo delle chiavi.
- Scoperta fonti:
  - non segue i redirect né la risoluzione DNS verso indirizzi privati;
  - sitemap e robots.txt non passano dal limitatore;
  - un robots.txt che risponde 401/403 viene trattato come «consenti».
- `config` delle fonti non validato (es. host Personio arbitrario); client httpx non chiusi.
- Nessun tetto agli annunci valutati per ricerca; JSON-LD non filtrato per ruolo.
- Dopo un errore AI in un lotto successivo, l'analisi approfondita dei lotti precedenti viene saltata.
- Un annuncio prima scartato e poi recuperato non toglie il conteggio dal riepilogo degli scarti.
- Fonti predefinite duplicate con due caricamenti contemporanei.
- `SearchSummary` non si aggiorna mentre la ricerca è in corso.
- Scoperta fallita contata come «ultima scoperta».
- `baseSalary` «1.400» letto come 1,4.
- `requirements` e `location` non ripuliti prima dell'AI.
- Soglia (70) e frequenze fisse: lo spec le vuole configurabili.
- Notifiche per gli annunci sopra soglia (spec §10.7).
