# Monitor in tempo reale — spec (05/12/2026)

Stato: **approvata dal capo il 05/12/2026**, con le correzioni qui incluse. Piano:
`docs/superpowers/plans/2026-12-05-monitor.md`. Confrontata con il codice di `main` (604ad7f). Riuso:
`docs/riuso/2026-12-05-ricerca-monitor.md`.

## Scopo
Una finestra piccola che mostra cosa sta facendo SearchJob mentre lo fa, leggibile da una persona. Serve al collaudo
del capo: capire se una cosa è partita, con quale AI, quanto è durata e perché è fallita.

Già presente: barra di stato e «Attività in corso» mostrano i soli lavori in coda. Le chiamate AI, le letture delle
fonti e le pianificazioni oggi non si vedono in tempo reale.

**Non è:** un visore di `server.log` (contiene errori e traceback grezzi, anche con dati personali), né uno storico
(si azzera al riavvio), né un posto da cui fermare o rilanciare lavori.

## Scelte del capo (05/12/2026)
Finestra circa 420×600 aperta con `window.open`, aggiornata da sola; eventi in italiano raggruppati per attività;
stato in alto (server, Ollama, browser, lavori in corso); filtri Tutto, AI, Fonti, Errori; dettaglio tecnico con un
clic; solo l'amministratore; mai dati personali in chiaro.

Correzioni all'approvazione: le fonti col loro nome (Indeed, Adecco: siti pubblici); i documenti solo col tipo
(«Carta d'identità», «CV»), mai il nome del file; il server MCP resta fuori; la voce «Monitor» la vede solo
l'amministratore; nella prima versione entrano anche scoperta di fonti e aziende, link morti, import a mano e
affinità (il capo vuole vedere tutto), quindi anche il ripiego AI sulla pagina.

## La finestra
```
┌ Monitor SearchJob ──────────────────── ⏸ ┐
│ ● Server  ● Ollama  ○ Browser  2 lavori  │
│ [Tutto] [AI] [Fonti] [Errori]            │
├──────────────────────────────────────────┤
│ 14:32  Ricerca annunci        in corso   │
│   ✓ Fonte Indeed · 34 annunci · 2,1 s    │
│   ✕ Fonte Adecco · rete · 10 s           │
│   … AI: Valutatore · sul PC · qwen3      │
│ 14:30  Lettura di un documento   fatta   │
│     Documento: Carta d'identità          │
│   ✓ AI: Estrattore · sul PC · 41 s       │
│       ▸ 1.820 + 410 token                │
│                         [↓ Vai in fondo] │
└──────────────────────────────────────────┘
```
- Un gruppo per attività (intestazione: ora, nome, stato, durata) con dentro le righe; le chiamate fuori da un lavoro
  (chat, un clic) fanno un gruppo da sole con il nome del ruolo.
- Una riga si crea all'inizio («in corso», con i secondi che scorrono) e si aggiorna alla fine: è ciò che serve
  quando un modello sul PC impiega minuti.
- Più recenti in basso; se si scorre in su lo scorrimento automatico si ferma. «Pausa» congela la vista.
- Esito con icona e parola, mai solo colore. Colori e caratteri da `docs/design/guida-stile.md`.
- Si apre da una voce «Monitor» visibile solo all'amministratore (`is_superuser`, anche in modalità utente unico);
  riaprirla riusa la stessa finestra. È la pagina `/monitor`, senza barra laterale.
- Server irraggiungibile o riavvio: «Mi ricollego…», poi riprende da solo. Uscita dall'account: la finestra lo
  segue.

## Che cosa si vede
| Tipo | Punto di emissione | Campi |
|---|---|---|
| Chiamata AI | `ai/runner.py::run_role`, attorno a `provider.complete` | ruolo, provider, modello, sul PC o cloud, durata, token (entrata, uscita, cache), esito, tentativo, riserva |
| Modello saltato | stessi salti di `run_role` | ruolo, modello, motivo da elenco (budget, privacy, serve conferma, non legge immagini, non avviabile) |
| AI non usata (aggiunta dopo la prova reale) | uscite di `run_role` senza nessuna chiamata | ruolo, motivo da elenco (nessun modello, chiave scelta sparita, serve il PC, tutti saltati); non esce se serve solo la conferma dell'utente; una riga per lavoro, conta tra gli «Errori», l'esito del lavoro non cambia |
| Verifica collegamento AI | `api/routes/ai_settings.py::verify_connection` | provider, esito, durata |
| Lettura di una fonte | `jobs/sources/__init__.py::fetch_source` | nome (ripulito) e tipo di fonte, annunci trovati, esito (ok, rimandata, da configurare, da aggiornare, errore), durata |
| Lavoro in background | `core/tasks.py::_execute` e `report` | nome da `task_labels`, stato, percentuale, tentativo, durata |
| Pianificazione | ciclo di `register_periodic` | nome; compare solo se produce eventi o fallisce |
| Documento riconosciuto | `documents/ingest.py`, `profiles/proposals.py` | tipo di documento da elenco chiuso |
| Scoperta di fonti | `jobs/find_sources.py`: `find_sites`, `add_by_hand`, `relearn`, `activate` | operazione, siti trovati o nome (ripulito) del sito, esito, durata |
| Scoperta di aziende | `companies/find.py::find_companies` | quante aziende, esito (ok, parziale, errore), durata; mai nomi né comune |
| Link morti | `jobs/search.py` (ciclo di `_pipeline`), `applications/quick_apply.py::link_alive` | controllati, morti (un evento per giro) |
| Import a mano | `jobs/manual.py::run_import_task` | da link o da testo, esito, durata |
| Ripiego AI sulla pagina | `jobs/find_sources.py::fallback_fetch` | nome (ripulito) della fonte, annunci, esito, durata |
| Affinità | `affinity/service.py::refresh` | annunci ricalcolati (solo se più di zero), durata |
| Errore del server | errori non gestiti delle richieste | modello della rotta (senza valori), classe dell'errore |

Esiti d'errore: categoria in italiano (rete, chiave non valida, limite raggiunto, non disponibile, risposta non
valida, troncata, interno) più il nome della classe. Il messaggio dell'errore non passa mai.

## Dati personali: esclusi per costruzione
- Ogni tipo di evento è un modello Pydantic con `extra="forbid"`; i campi sono numeri, valori di un elenco chiuso o
  identificatori nostri (ruolo, tipo di fonte, rotta).
- **Eccezioni dichiarate alla regola «niente testo libero»:** il nome della fonte (anche di un sito scoperto) e il
  nome del modello AI.
  - Nome della fonte: può averlo scritto l'utente. Passa sempre da una pulizia applicata dallo schema: un indirizzo
    (`://` o `www.`) diventa il solo host; email e numeri di 6 o più cifre (anche separate da spazi, punti, trattini)
    tolti; spazi uniti; massimo 60 caratteri; se non resta nulla si mostra il tipo di fonte. Limite noto: un nome di
    persona scritto dall'utente nel nome della fonte si vede.
  - Nome del modello: email tolte, indirizzi ridotti all'host, massimo 80 caratteri (le cifre restano: sono versioni).
- **Documenti: solo il tipo**, da un elenco chiuso: i tipi di `documents/data/tipi.yaml` e le etichette di
  `documents/identity.py`, più «Documento d'identità», «CV» e «Documento». `Document.doc_type` nel codice **non** è
  chiuso (per i documenti non riconosciuti sul PC è la stringa libera dell'Analista, `roles/analista_documenti`): ciò
  che non è nell'elenco diventa «Documento». Mai il nome del file.
- Restano fuori: testi inviati o ricevuti, `Task.detail`, `payload`, `result`, `error`, `AiCall.error`,
  `Source.last_error`, nomi dei collegamenti AI, aziende, comuni, titoli, percorsi e query degli URL, nomi di file,
  email, identificativo e nome del profilo.
- Le frasi italiane si compongono nel frontend da quei campi. I lavori hanno il nome generico di `task_labels`; le
  fasi di `report` si vedono solo come percentuale.
- Test obbligatorio: stringhe-spia messe in payload, nome del file, testo del documento, percorso ed email nel nome o
  nell'indirizzo di una fonte, messaggio d'errore, risposta del provider finto, profilo; si fanno girare lavori veri e
  nessuna spia compare nel flusso né nello stato.

## Come è fatto
- **Modulo `backend/searchjob/monitor/`**, interfaccia piccola: `publish(evento)`, `step(evento)` (inizio e fine di
  un'operazione) e `activity(...)` (contesto che lega gli eventi con un `activity_id` via `contextvars`). Sincrono,
  thread-safe, non solleva mai di suo: un guasto del monitor non ferma un lavoro. Chi vuole aggiungere un tipo di
  evento aggiunge uno schema, senza toccare il resto.
- **`core` non importa `monitor`:** `core/tasks.py` espone un aggancio che `monitor` registra quando viene importato;
  `core/browser.py` tiene il suo contatore e il monitor lo legge.
- **Memoria:** `deque(maxlen=500)` con `Lock`, id `avvio:numero`. Nessuna tabella, nessuna migrazione.
- **Rotte** (solo amministratore): `GET /monitor/stream` (SSE con `fastapi.sse`, già installato; legge il buffer ogni
  0,5 s) e `GET /monitor/status`. Il flusso controlla il permesso con una sessione del database che chiude subito.
- **Riconnessione:** il client manda `Last-Event-ID`; se l'id è di un altro avvio o troppo vecchio il server manda
  «azzera» e tutto il buffer. Lo stream si chiude da solo dopo 25 s, per non trattenere il riavvio di uvicorn
  (rischio noto, da provare davvero).
- **Frontend:** rotta di primo livello `routes/monitor.tsx` (controllo `is_superuser`, anche in modalità utente
  unico), `components/Monitor/`, lettura con il client già generato `client/core/serverSentEvents.gen.ts` (manda il
  token; `EventSource` non può).

## Stato in alto
Chiesto ogni 5 s, solo a finestra visibile.
- **Server:** collegato o no, secondo il flusso.
- **Ollama:** oggi non esiste un controllo in tempo reale; si chiede l'elenco modelli ai collegamenti locali con
  tempo massimo 1 s e memoria di 10 s. «Non collegato» se non ce ne sono.
- **Browser:** non c'è un browser sempre aperto, ogni uso apre e chiude Chromium. Un contatore in `core/browser.py`
  dice «in uso» o «fermo» (non se Chromium è installato: lo si scopre dall'errore).
- **Lavori:** numero in coda e in corso.

## Limiti dichiarati della prima versione
- Il server MCP (`python -m searchjob mcp`) è un processo separato e resta fuori (scelta del capo): le sue chiamate AI
  non compaiono. Lo stesso vale per gli script lanciati a mano (es. `jobs/site_survey`).
- Non compare la modalità sviluppo (agente).
- Le azioni dell'utente senza AI, fonti o lavori (salvare una nota) non sono eventi.
- La storia è di al massimo 500 voci e si azzera al riavvio.

## Approcci considerati
1. **Bus in memoria + SSE (scelto):** immediato, copre l'inizio delle operazioni, niente migrazioni. Si perde al
   riavvio e non vede altri processi.
2. **Interrogare le tabelle (`ai_call`, `task`, `source`):** vede anche MCP, ma `ai_call` si scrive solo a fine
   chiamata, non ha durata né sul PC/cloud, le letture delle fonti non hanno una riga e servirebbero migrazioni.
3. **Leggere `server.log`:** quasi gratis, ma illeggibile e con dati personali. Scartato.

Vale la pena: sì, per il collaudo e per capire attese e fallimenti dei modelli; costo stimato quattro tappe.

## Prove
- Contratto degli schemi, buffer, ripresa e «azzera»; 401/403 per chi non è amministratore.
- Il test delle stringhe-spia qui sopra.
- E2E della finestra con eventi veri: rotta di prova in `api/routes/private.py` (solo in sviluppo) che pubblica
  eventi finti; filtri, raggruppamento, dettaglio, ricollegamento; più un lavoro vero senza AI.
- Prova reale: riavvio con il monitor aperto, su Windows (e Linux in CI), e una lettura con Ollama.

## Tappe
1. M1: modulo `monitor`, schemi, buffer, rotte, stato, privacy (complessa).
2. M2: finestra, filtri, stato, voce di menu, E2E.
3. M3: emissione da AI, lavori, pianificazioni, fonti, documenti, errori (complessa).
4. M4: scoperta, link morti, import a mano, ripiego AI, affinità, verifica del collegamento, prova reale.

Dipendenze e file nel piano. M3 tocca `ai/runner.py` e `core/tasks.py`: parte dopo l'unione delle PR #98, #101 e #102.
