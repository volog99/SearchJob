# Velocità T4 — misure prima e dopo (11/11/2026)

Misure con `scripts/misure.sh` (build di produzione, preview su :5173, backend su :8000 con il database delle prove
E2E, profilo finto con annunci e documenti). «Prima» = `main` prima di T4 (commit f71d405), stesso script.

| Misura | Prima | Dopo | Obiettivo (spec §3) |
|---|---|---|---|
| JS alla prima apertura del Pannello | 1764 kB (569 kB gzip) | 734 kB (243 kB gzip) | sotto 700 kB (230 kB gzip) |
| Richieste al minuto sul Profilo fermo | 60 | 0–2 | sotto 5 |
| Richieste al ritorno su una pagina letta da meno di 30 s | 9 | 0 | nessuna |
| Attesa per pagina nelle fonti JSON-LD | 4 s (due attese) | 2 s (una) | 2 s |

## Cosa ha fatto la differenza
- Appunti (tiptap, 576 kB) e Assistente caricati al primo uso; primo avvio e «Gestisci profili» pure.
- zod (79 kB) usciva nel bundle d'ingresso perché gli schemi stavano nei file di rotta: le chiamate `z.object()`
  restano nel file di riferimento anche con `autoCodeSplitting`. Ora stanno in `components/Auth/authSchemas.ts`.
- recharts (387 kB) serviva solo all'Andamento: sostituito da un grafico SVG di 120 righe; libreria tolta.
- `staleTime` 30 s e precaricamento al passaggio del mouse; riletture a intervallo solo mentre un'attività lavora
  (`useBusyPoll`), con una rilettura unica a lavoro finito; barra in alto solo per i caricamenti senza dati a schermo.
- Ricerca in Contatti e Archivio con attesa di 250 ms e risultati precedenti a schermo.
- Righe degli annunci memoizzate e `content-visibility: auto`: niente `@tanstack/react-virtual` (nessuna
  dipendenza nuova, regola dell'utente dell'11/11/2026).
- Backend: pragma `synchronous=NORMAL`, `busy_timeout`, `cache_size`, `temp_store`, `PRAGMA optimize` all'avvio;
  un client HTTP condiviso per i provider AI; un'attesa per pagina nelle fonti; annunci noti letti una volta per
  ricerca (`KnownJobs`); indice su `task.updated_at` e pulizia dei task conclusi da più di 30 giorni; PDF aperto una
  volta da pdfplumber.

## Cosa resta sopra l'obiettivo del JS
Mancano 34 kB (13 kB gzip). Il pezzo più grande è il client API generato con axios (111 kB): `sdk.gen.ts` usa classi
con metodi statici (`strategy: "byTags"`), che non si possono alleggerire togliendo il codice inutilizzato. Per scendere
sotto l'obiettivo serve generare funzioni singole e cambiare le 287 chiamate `XService.metodo(...)`: è un lavoro a sé,
da valutare in una tappa dedicata.

## Non fatto, con il motivo
- Chunk separato dei vendor: in locale non migliora nulla (nessuna cache da preservare tra versioni).
- Riuso di Chromium fra un PDF e l'altro: Playwright sincrono è legato al thread e i lavori girano su più corsie;
  i PDF sono rari, il rischio non vale il guadagno.
- Assistente (`assistant/tools.py`) e Pannello (`dashboard/service.py`): già una sola query; nessun N+1 trovato.
