# Riuso: monitor in tempo reale (05/12/2026)

Finestra piccola (circa 420x600) con eventi in italiano, solo amministratore, senza dati personali.
Licenze lette con l'API GitHub (file LICENSE). Destinazione indicata nell'incarico: AGPL-3.0 (oggi il repo non ha ancora
un file di licenza). MIT, BSD, Apache-2.0 e MPL-2.0 sono compatibili con AGPL-3.0; copiando si conserva la nota di licenza.

## Già nel progetto

| Cosa | Dove | Uso per il monitor |
|---|---|---|
| FastAPI 0.162.2 con `fastapi.sse` (`EventSourceResponse`, `ServerSentEvent`, ping ogni 15 s) | `backend/.venv`, `backend/uv.lock` | trasporto, senza dipendenze nuove |
| Client SSE con `Authorization`, `Last-Event-ID` e nuovi tentativi (generato da hey-api) | `frontend/src/client/core/serverSentEvents.gen.ts` | lettura dello stream; `EventSource` non manda il token |
| Stream SSE a mano | `api/routes/assistant.py`, `frontend/src/lib/sse.ts` | riferimento |
| `AdminUser` | `api/deps.py` | permesso della rotta |
| `AiCall`, `_record`, `run_role` | `ai/runner.py` | punto di emissione AI; durata e locale/cloud non sono salvati, si misurano lì |
| `fetch_source`, `sources_client` | `jobs/sources/__init__.py`, `jobs/search.py` | punto di emissione fonti |
| `_execute`, `report`, `LABELS` | `core/tasks.py`, `core/task_labels.py` | lavori e nomi italiani |
| `/utils/health-check/` | `api/routes/utils.py` | stato del server |

`third_party/`: nessun file con SSE o bus di eventi. In `docs/riuso/` nessuna ricerca precedente sul monitor
(`2026-12-04-riuso-area-app.md` scarta Langfuse e Phoenix come server troppo pesanti).

## Pezzi online

| Pezzo | Fonte (URL, percorso) | Licenza | Uso | Cosa fa risparmiare | Adattamento | Rischi |
|---|---|---|---|---|---|---|
| Endpoint SSE con id e ripresa | https://fastapi.tiangolo.com/tutorial/server-sent-events/ | MIT | libreria già presente | formato, ping, intestazioni | `since(Last-Event-ID)` sul buffer | l'esempio non ha buffer né bus |
| Ring buffer | https://github.com/mostlygeek/llama-swap `internal/ring/buffer.go` | MIT | (b) idea: in Python è `deque(maxlen=N)` | disegno | lock + contatore progressivo | nessuno |
| Campi di un'attività LLM | llama-swap `internal/store/activity.go`, `ui/src/components/ActivityTable.svelte` | MIT | (b), UI in Svelte | scelta delle colonne: ora, modello, locale/remoto, tipo, esito, token, cache, token/s, durata | ruolo italiano al posto del percorso HTTP; niente cattura del contenuto | non copiare le "capture" di richieste e risposte |
| Raffiche, tetto righe, pausa allo scorrimento | https://github.com/amir20/dozzle `assets/composable/logs/eventStreams.ts`, `assets/components/logs/ScrollableView.vue` | MIT | (b), UI in Vue | comportamento del visore: accumulo e scrittura a blocchi, taglio sospeso in pausa, pulsante "vai in fondo" | hook React di poche righe | nessuno |
| Aggancio in fondo | https://github.com/stackblitz-labs/use-stick-to-bottom `src/useStickToBottom.ts` | MIT | copia possibile, sconsigliata | gestione fine dello scorrimento | circa 17 KB pensati per chat in streaming: bastano `scrollTop` e un flag | codice sovradimensionato |
| Buco dopo riconnessione | https://qwenlm.github.io/qwen-code-docs/en/developers/daemon/10-event-bus/ e https://github.com/nexu-io/open-design/issues/5411 | non verificata | (b) solo idea | evita perdite silenziose | cursore troppo vecchio o server riavviato: evento "azzera" e rimando del buffer | nessuno |
| `sse-starlette` | https://github.com/sysid/sse-starlette | BSD-3 | no: dipendenza nuova | chiusura automatica allo spegnimento | solo come riferimento per il problema sotto | doppione di `fastapi.sse` |
| `encode/broadcaster` | https://github.com/encode/broadcaster | BSD-3 | no: archiviato, dipendenza | poco: serve per più processi | - | non mantenuto |
| `react-logviewer` | https://github.com/melloware/react-logviewer | MPL-2.0 | no: dipendenza | righe di testo virtualizzate | non raggruppa per attività | pensato per log grezzi |
| Logdy | https://github.com/logdyhq/logdy-core | Apache-2.0 | no: (a) sarebbe un processo esterno | visore pronto | non sa di ruoli, italiano né permessi | binario in più da installare |
| llm.log | https://github.com/lanesket/llm.log | MIT | no | - | è un proxy che salva prompt e risposte | contrario alla regola sulla privacy |

Nessun componente trovato fa insieme raggruppamento per attività, italiano e finestra compatta: l'interfaccia si scrive
con i componenti `ui` esistenti. La ricerca non è esaustiva. Nessun pezzo GPL/AGPL è proposto.

## Disegno suggerito (da confermare nella spec)

- **Bus** (`core/events.py`): `publish()` sincrono, mai un'eccezione; `deque(maxlen=500)` con `threading.Lock`; id
  `avvio:numero`. Il generatore asincrono legge `since(id)` ogni 0,5 s: basta per un utente ed evita code per
  abbonato e `loop.call_soon_threadsafe`. Gli eventi di altri processi (CLI, MCP separato) non compaiono.
- **Gruppi**: ogni evento ha `activity_id` (`contextvars`, come `_current` in `core/tasks.py`) e fase
  inizio/passo/fine; il frontend aggiorna la stessa scheda. L'evento "inizio" serve prima di `provider.complete`.
- **Allowlist**: un modello Pydantic per tipo di evento con `extra="forbid"`, campi enumerati o numerici; nessun testo
  libero. Esclusi: `Task.detail`, `payload`, `Task.error`, `AiCall.error`, `Source.last_error`, URL completi (la query
  contiene le ricerche), nomi di file, etichette scritte dall'utente (connessioni, fonti personali). Errori come
  categoria + classe dell'eccezione. Il messaggio italiano si compone nel frontend. Un test inietta dati finti
  riconoscibili e controlla che non escano dallo stream. Una redazione a espressioni regolari non basta da sola.
- **Dettaglio al clic**: solo i campi dell'allowlist (non il traceback).
- **Stato in alto**: istantanea periodica separata dal flusso (server, Ollama, browser, lavori in corso).

## Rischio principale

Uno stream aperto può ritardare o bloccare lo spegnimento e il riavvio di uvicorn
(https://github.com/encode/uvicorn/discussions/2327); il progetto avvia con `fastapi run` e ha il riavvio per gli
aggiornamenti (`RESTART_ON_APPLY`). Proposta non ancora provata: lo stream si chiude da solo dopo circa 25 s e il
client riprende con `Last-Event-ID`. Serve una prova reale di riavvio con il monitor aperto, su Windows e Linux.

## Consiglio

1. Usare `fastapi.sse`, il client SSE generato e `AdminUser`; bus proprio con `deque` (nessuna dipendenza nuova).
2. Prendere come idee i campi di llama-swap e il comportamento dello scorrimento di Dozzle; nessun codice da copiare.
3. Privacy per costruzione (schemi chiusi, niente testo libero) e prova del riavvio come criteri di accettazione.
