# Ricerca di riuso — analisi completa (11/11/2026)

Ricerca online fatta per la richiesta «trova errori, progetti da riusare, velocità e grafica». Sono esclusi i progetti
già in `third_party/` e quelli già valutati negli altri file di `docs/riuso/`. Ogni voce è stata controllata su una
fonte aperta; i limiti della verifica sono in fondo.

## A. Progetti e fonti nuove

| Cosa | Licenza e stato | Pezzo utile → modulo | Uso |
|---|---|---|---|
| [sqlite-vec](https://github.com/asg017/sqlite-vec) | MIT/Apache-2.0, v0.1.9 (pre-1.0) | tabella `vec0` per vicini più prossimi su annunci e profilo → `jobs` | dipendenza |
| [model2vec](https://github.com/MinishLab/model2vec) | MIT, attivo | embedding statici su CPU (solo numpy), modello `potion-multilingual-128M` → `jobs` (affinità, doppioni) | dipendenza |
| [fastembed](https://github.com/qdrant/fastembed) | Apache-2.0, attivo | alternativa ONNX senza PyTorch (`multilingual-e5-small`, reranker) | dipendenza alternativa |
| [Ollama `/api/embed`](https://docs.ollama.com/capabilities/embeddings) | — | embedding in blocco senza dipendenze Python → `ai` | solo idea |
| [FlashRank](https://github.com/PrithivirajDamodaran/FlashRank) | Apache-2.0 | reranker senza torch (~150 MB); licenze dei modelli da controllare | solo se serve |
| [Ricerca ibrida FTS5 + vettori](https://simonwillison.net/2024/Oct/4/hybrid-full-text-search-and-vector-search-with-sqlite/) | articolo | una query SQL che fonde le due classifiche (RRF) → `jobs` | solo idea |
| [Arbeitnow API](https://www.arbeitnow.com/blog/job-board-api) | gratuita, senza chiave | annunci europei presi dagli ATS → `jobs/sources/arbeitnow.py` | file nuovo |
| [Remotive, RemoteOK, Himalayas](https://dev.to/scrapemint/four-remote-job-boards-have-free-public-apis-here-is-one-schema-for-all-of-them-j1f) | gratuite, link alla fonte obbligatorio | fonti «da remoto», spente di default | file nuovo |
| [Careerjet API v4](https://www.careerjet.im/partners/api) | serve una chiave da editore | fonte generalista; locale `it_IT` non confermato | da verificare |
| [ghost-post](https://github.com/judahpaul16/ghost-post) | MIT | tabella dei pesi dell'«annuncio fantasma» (oltre 30/60 giorni, senza scadenza, assente dalla pagina ATS) → `jobs` | file da adattare |
| [Datapizza salaries](https://huggingface.co/datasets/datapizza-ai-lab/salaries) | **CC-BY-NC-4.0** | RAL per ruolo, provincia ed esperienza (solo tech) → confronto offerte | solo uso personale, mai ridistribuire |
| [jlog](https://github.com/brgv-code/jlog) | MIT | estensione Chrome MV3 «salva annuncio» verso localhost | file da adattare |
| [JobTrail](https://github.com/hrshl21/JobTrail) | MIT | promemoria dei solleciti due volte al giorno | solo idea |
| [OpenApply](https://github.com/SergeyKhval/OpenApply) | MIT | importazione di candidature da link o CSV | solo idea |
| [InterviewOps](https://github.com/AnkitParekh007/interviewOps) | MIT | `rubrics/` (voti 1–5) e `modes/` (13 formati) → ruolo colloquio | file da adattare |
| [esco-skill-extractor](https://github.com/KonstantinosPetrakis/esco-skill-extractor) | MIT, richiede torch | soglie di somiglianza 0,6 e 0,55, rifattibili con model2vec + ESCO già presente | solo idea |
| ShortList, VibeHired | AGPL-3.0; MIT + Commons Clause | — | da non usare |

SIISL: nessuna API pubblica di lettura, solo caricamento XML per le aziende.

## B. Velocità e fluidità

Stato di partenza verificato nel codice: WAL e `foreign_keys` già attivi (`backend/searchjob/core/db.py`);
`autoCodeSplitting` già attivo (`frontend/vite.config.ts`); in `frontend/src/main.tsx` mancano `defaultPreload` e uno
`staleTime` globale (oggi ogni dato è subito «vecchio» e si ricarica a ogni apertura di pagina e a ogni ritorno sulla finestra).

| Tecnica | Guadagno | Costo o rischio | Documentazione |
|---|---|---|---|
| Pragma SQLite: `synchronous=NORMAL`, `busy_timeout`, `cache_size`, `mmap_size`, `temp_store=MEMORY`, `PRAGMA optimize` | scritture più rapide, meno attese | un blackout può perdere l'ultima transazione; il DB resta coerente | [pragma](https://sqlite.org/pragma.html) |
| FTS5 (tabella a contenuto esterno, trigger, `bm25()`, `unicode61`) | ricerca vera su annunci, aziende, contatti | migrazione in SQL puro e ricostruzione iniziale | [fts5](https://sqlite.org/fts5.html) |
| Tipo di ritorno o `response_model` sulle rotte | serializzazione in Rust; orjson non serve | controllare le rotte che restituiscono `dict` | [FastAPI](https://fastapi.tiangolo.com/advanced/custom-response/) |
| `GZipMiddleware` | risposte grandi più leggere | in locale guadagno minimo | [middleware](https://fastapi.tiangolo.com/advanced/middleware/) |
| SSE nativo (`fastapi.sse.EventSourceResponse`) | avanzamento in tempo reale al posto del polling | ripresa con `Last-Event-ID` a mano | [SSE](https://fastapi.tiangolo.com/tutorial/server-sent-events/) |
| `defaultPreload: "intent"` + `defaultPreloadStaleTime: 0` | pagina pronta al clic | più richieste al passaggio del mouse | [Router](https://tanstack.com/router/latest/docs/framework/react/guide/preloading) |
| `staleTime` globale (30–60 s) | niente ricarichi a ogni pagina | invalidare dopo ogni mutazione | [Query](https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults) |
| Cache persistente (`PersistQueryClientProvider`) | riapertura istantanea | dati personali in `localStorage`: da valutare | [Query](https://tanstack.com/query/latest/docs/framework/react/plugins/persistQueryClient) |
| Aggiornamenti ottimistici (`onMutate` con ripristino, `useOptimistic`) | nessuna attesa visibile | codice di ripristino | [Query](https://tanstack.com/query/latest/docs/framework/react/guides/optimistic-updates) |
| TanStack Virtual | elenchi lunghi fluidi | altezze variabili da misurare | [Virtual](https://tanstack.com/virtual/latest/docs/introduction) |
| `<ViewTransition>` (React 19.3) e `defaultViewTransition` del router | passaggi di pagina animati | anima solo dentro una transizione | [React 19.3](https://react.dev/blog/2026/09/09/react-19-3) |
| React Compiler 1.0 | meno ridisegni senza `useMemo` a mano | richiede di lasciare `plugin-react-swc` | [installazione](https://react.dev/learn/react-compiler/installation) |
| Chunk manuali in Vite 8 (`codeSplitting.groups`) | librerie pesanti fuori dal primo caricamento | un chunk `runtime` in più | [Rolldown](https://rolldown.rs/in-depth/manual-code-splitting) |
| Precaricamento del font latin | testo stabile subito | precaricare troppo rallenta | [Fontsource](https://fontsource.org/docs/getting-started/preload) |

## C. Grafica e sensazione d'uso

Già installati e da sfruttare di più: cmdk, sonner, dnd-kit, recharts, TanStack Table.

| Elemento | Libreria o fonte | Nota |
|---|---|---|
| Scorciatoie | [@tanstack/react-hotkeys](https://github.com/TanStack/hotkeys), MIT, **beta** | da elencare nella palette dei comandi |
| Giro guidato | [driver.js](https://github.com/kamranahmedse/driver.js), MIT, ~5 KB | primo avvio |
| Numeri animati | [number-flow](https://github.com/barvian/number-flow), MIT | riquadri del Pannello |
| Tabelle | [tablecn](https://github.com/sadmann7/tablecn), MIT | filtri e barra azioni sulla selezione; basato su Next.js → file da adattare |
| Grafici accessibili | [shadcn chart](https://ui.shadcn.com/docs/components/chart) | `accessibilityLayer` |
| Regole di rifinitura | [Vercel Web Interface Guidelines](https://vercel.com/design/guidelines) | scheletri dopo 150–300 ms e per almeno 300–500 ms, `tabular-nums`, filtri nell'URL |
| Riferimenti (solo idee) | Linear, Attio, Huntr, Raycast | densità, stessa lista in tabella o bacheca, metriche della bacheca, barra azioni |

## Le 12 cose con il miglior rapporto beneficio/costo

1. `defaultPreload: "intent"`: due righe, navigazione percepita come immediata.
2. `staleTime` globale: toglie i ricarichi a ogni pagina e a ogni ritorno sulla finestra.
3. Pragma SQLite: poche righe in `db.py`.
4. FTS5 su annunci, aziende e contatti, collegata alla palette dei comandi.
5. Aggiornamenti ottimistici nella bacheca e regole degli scheletri.
6. SSE nativo per i lavori lunghi.
7. Scorciatoie da tastiera elencate nella palette.
8. Punteggio «annuncio fantasma» sui dati già raccolti.
9. model2vec + sqlite-vec: affinità e doppioni semantici in locale, senza token.
10. Fonte Arbeitnow.
11. TanStack Virtual, solo se gli elenchi superano qualche centinaio di righe.
12. React Compiler: guadagno reale ma con cambio di plugin; prima misurare.

## Limiti della verifica

- `www.starlette.io` non raggiungibile: usato il sorgente su GitHub.
- L'API di GitHub era bloccata: per OpenApply, JobTrail, esco-skill-extractor, number-flow, tablecn e hotkeys manca
  la data dell'ultimo commit.
- Il locale `it_IT` di Careerjet e i limiti di Arbeitnow non sono confermati da una fonte ufficiale.
