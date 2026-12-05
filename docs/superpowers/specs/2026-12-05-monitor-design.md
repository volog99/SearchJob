# Monitor in tempo reale — spec (05/12/2026)

Stato: **in attesa dell'ok del capo**. Confrontata con il codice di `main` (604ad7f). Riuso:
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

## La finestra
```
┌ Monitor SearchJob ──────────────────── ⏸ ┐
│ ● Server  ● Ollama  ○ Browser  2 lavori  │
│ [Tutto] [AI] [Fonti] [Errori]            │
├──────────────────────────────────────────┤
│ 14:32  Ricerca annunci        in corso   │
│   ✓ Fonte Adzuna · 34 annunci · 2,1 s    │
│   ✕ Fonte Greenhouse · rete · 10 s       │
│   … AI: Valutatore · sul PC · qwen3      │
│ 14:30  Lettura di un documento   fatta   │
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
- Si apre da una voce «Monitor» visibile solo all'amministratore; riaprirla riusa la stessa finestra. È la pagina
  `/monitor`, senza barra laterale.
- Server irraggiungibile o riavvio: «Mi ricollego…», poi riprende da solo. Uscita dall'account: la finestra lo
  segue.

## Che cosa si vede
| Tipo | Punto di emissione | Campi |
|---|---|---|
| Chiamata AI | `ai/runner.py::run_role`, attorno a `provider.complete` | ruolo, provider, modello, sul PC o cloud, durata, token (entrata, uscita, cache), esito, tentativo, riserva |
| Modello saltato | stessi salti di `run_role` | ruolo, modello, motivo da elenco (budget, privacy, serve conferma, non legge immagini, non avviabile) |
| Verifica collegamento AI | `api/routes/ai_settings.py` | provider, esito, durata |
| Lettura di una fonte | `jobs/sources/__init__.py::fetch_source` | tipo di fonte, annunci trovati, esito (ok, rimandata, da configurare, da aggiornare, errore), durata |
| Lavoro in background | `core/tasks.py::_execute` e `report` | nome da `task_labels`, stato, percentuale, tentativo, durata |
| Pianificazione | ciclo di `register_periodic` | nome; compare solo se produce eventi o fallisce |
| Errore del server | errori non gestiti delle richieste | modello della rotta (senza valori), classe dell'errore |

Esiti d'errore: categoria in italiano (rete, chiave non valida, limite raggiunto, non disponibile, risposta non
valida, troncata, interno) più il nome della classe. Il messaggio dell'errore non passa mai.

## Dati personali: esclusi per costruzione
- Ogni tipo di evento è un modello Pydantic con `extra="forbid"`; i campi sono numeri, valori di un elenco chiuso o
  identificatori nostri (ruolo, tipo di fonte, rotta). L'unico testo esterno è il nome del modello AI.
- Restano fuori: testi inviati o ricevuti, `Task.detail`, `payload`, `result`, `error`, `AiCall.error`,
  `Source.last_error`, nomi di fonti e collegamenti scritti dall'utente, aziende, titoli, URL, nomi di file, email,
  identificativo e nome del profilo.
- Le frasi italiane si compongono nel frontend da quei campi: dal backend non arriva testo libero.
- Conseguenza: la fonte compare con il tipo («Greenhouse»), non con il nome dell'azienda; il lavoro con il nome
  generico («Lettura di un documento»), non con quello del file. Le fasi di `report` si vedono solo come percentuale.
- Test obbligatorio: stringhe-spia messe in payload, nome del documento, nome della fonte, messaggio d'errore,
  risposta del provider finto; si fanno girare lavori veri e nessuna spia compare nel flusso né nello stato.

## Come è fatto
- **Modulo `backend/searchjob/monitor/`**, interfaccia piccola: `publish(evento)` e `activity(nome)` (contesto che
  lega gli eventi con un `activity_id` via `contextvars`). Sincrono, thread-safe, non solleva mai: un guasto del
  monitor non ferma un lavoro. Chi vuole aggiungere un tipo di evento aggiunge uno schema, senza toccare il resto.
- **Memoria:** `deque(maxlen=500)` con `Lock`, id `avvio:numero`. Nessuna tabella, nessuna migrazione.
- **Rotte** (entrambe `AdminUser`): `GET /monitor/stream` (SSE con `fastapi.sse`, già installato; legge il buffer
  ogni 0,5 s) e `GET /monitor/status`. La rotta non tiene aperta una sessione del database.
- **Riconnessione:** il client manda `Last-Event-ID`; se l'id è di un altro avvio o troppo vecchio il server manda
  «azzera» e tutto il buffer. Lo stream si chiude da solo dopo 25 s, per non trattenere il riavvio di uvicorn
  (rischio noto, da provare davvero).
- **Frontend:** rotta di primo livello `routes/monitor.tsx` (controllo `is_superuser`, anche in modalità utente
  unico), `components/Monitor/`, lettura con il client già generato `client/core/serverSentEvents.gen.ts` (manda il
  token; `EventSource` non può).

## Stato in alto
Chiesto ogni 5 s, solo a finestra visibile.
- **Server:** collegato o no, secondo il flusso.
- **Ollama:** oggi non esiste un controllo in tempo reale; si aggiunge `list_models()` sui collegamenti locali con
  tempo massimo 1 s e memoria di 10 s. «Non collegato» se non ce ne sono.
- **Browser:** non c'è un browser sempre aperto, ogni uso apre e chiude Chromium. Un contatore in `core/browser.py`
  dice «in uso» o «fermo» (non se Chromium è installato: lo si scopre dall'errore).
- **Lavori:** numero in coda e in corso.

## Limiti dichiarati della prima versione
- Il server MCP (`python -m searchjob mcp`) è un processo separato: le sue chiamate AI non compaiono.
- Non compaiono: modalità sviluppo (agente), calcolo dell'affinità sul PC, e le letture fuori da `fetch_source`
  (scoperta di fonti e aziende, controllo dei link morti, import a mano, ripiego AI sulla pagina). Le chiamate AI
  fatte lì dentro compaiono comunque.
- Le azioni dell'utente senza AI, fonti o lavori (salvare una nota) non sono eventi.

## Approcci considerati
1. **Bus in memoria + SSE (scelto):** immediato, copre l'inizio delle operazioni, niente migrazioni. Si perde al
   riavvio e non vede altri processi.
2. **Interrogare le tabelle (`ai_call`, `task`, `source`):** vede anche MCP, ma `ai_call` si scrive solo a fine
   chiamata, non ha durata né sul PC/cloud, le letture delle fonti non hanno una riga e servirebbero migrazioni.
3. **Leggere `server.log`:** quasi gratis, ma illeggibile e con dati personali. Scartato.

Vale la pena: sì, per il collaudo e per capire attese e fallimenti dei modelli; costo stimato tre tappe piccole.

## Prove
- Contratto degli schemi, buffer, ripresa e «azzera»; 401/403 per chi non è amministratore.
- Il test delle stringhe-spia qui sopra.
- E2E della finestra con eventi veri: rotta di prova in `api/routes/private.py` (solo in sviluppo) che pubblica
  eventi finti; filtri, raggruppamento, dettaglio, ricollegamento.
- Prova reale: riavvio con il monitor aperto, su Windows (e Linux in CI), e una lettura con Ollama.

## Tappe indicative (il piano dopo l'ok)
1. Modulo `monitor`, rotte, privacy e ripresa (complessa).
2. Finestra, filtri, stato, E2E.
3. Emissione da AI, fonti, lavori, pianificazioni, errori (complessa).

**Dipendenze:** la tappa 3 tocca `ai/runner.py` e `core/tasks.py`, oggi modificati dalle PR aperte #98, #101 e #102:
parte dopo la loro unione. Le tappe 1 e 2 non si sovrappongono.

## Domande per il capo (proposta già scritta sopra)
1. Fonti e documenti solo con il tipo, senza nome di azienda o file: va bene? (consigliato sì)
2. Il server MCP resta fuori dalla prima versione? (consigliato sì)
3. Voce «Monitor» nel menu, solo per l'amministratore: va bene? (consigliato sì)
