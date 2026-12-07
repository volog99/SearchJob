# Architettura

Com'è fatto SearchJob è descritto in [`../MAPPA.md`](../MAPPA.md): «Pezzi principali», «Moduli del backend»,
«Contratti e punti di estensione» e una voce per ogni file. Quando cambia la struttura si aggiorna quello (anche le
righe che un branch aperto prima del 07/12/2026 aggiungeva qui). Qui restano lo schema d'insieme e gli strumenti di
sviluppo, che nella copia personale non esistono. Perché è fatto così:
[`superpowers/specs/2026-11-08-searchjob-design.md`](superpowers/specs/2026-11-08-searchjob-design.md); stato e
prossimi passi: [`roadmap.md`](roadmap.md).

## Schema
```mermaid
flowchart LR
  U[Browser dell'utente] -->|http://localhost:8000| F[Interfaccia React<br/>frontend/src]
  F -->|API REST, token automatico| A[FastAPI<br/>backend/searchjob/api]
  A --> M[Moduli di dominio<br/>backend/searchjob/*]
  M --> DB[(SQLite WAL<br/>data/, migrazioni Alembic)]
  M --> V[Cassaforte<br/>chiave in data/vault.key]
  M --> R[ai/runner.py]
  R -->|privacy.pseudonymize prima| P{Provider AI}
  P --> P1[anthropic]
  P --> P2[openai_compat<br/>anche Ollama locale]
  P --> P3[claude_cli]
  P2 --> P4[nuextract<br/>formato NuExtract su Ollama]
  R -.->|prompt| RO[roles/&lt;ruolo&gt;/]
  M --> J[Fonti annunci<br/>jobs/sources, ATS]
  M --> X[Connettori MCP, mail, OSRM]
```

## Strumenti di sviluppo
- **Controlli:**
  - `scripts/quick.sh`: test, lint e build senza E2E;
  - `scripts/check.sh`: con gli E2E. Dal 03/12/2026 entrambi girano su GitHub Actions, non sul PC: in locale solo
    il file di test che si sta scrivendo e il lint dei file toccati (AGENTS.md, «Ogni task»);
  - `scripts/e2e.sh`: gli E2E sull'interfaccia compilata (`vite build` una volta per esecuzione) servita dal
    backend delle prove su :8010, come nell'app vera, con database e `data/` propri in una cartella temporanea,
    mai l'app vera; `--dev` usa invece il server di sviluppo di Vite su :5180 (solo in locale, errore 420); il setup chiude il giro iniziale e crea un profilo; un test fallito
    lascia la schermata in `frontend/test-results/`, caricata come artefatto del job; la traccia è spenta e si accende
    per una diagnosi con `--trace retain-on-failure` (errore 424);
  - `.github/workflows/check.yml`: verifica su GitHub Actions per ogni PR verso `main`, su Linux e Windows (check.sh senza E2E + 3 giri di E2E per sistema); gratuita perché il repo è pubblico. Si lancia anche a mano (`gh workflow run Verifica -R volog99/SearchJob --ref <branch>`), utile quando il PC non ha memoria per gli E2E.
  - i test del backend usano un database in una cartella temporanea per processo: due suite insieme non si
    toccano;
  - `scripts/prepr.sh`: residui di debug, client TypeScript allineato all'API, tipi, avviso sulla roadmap.
- **Altro:**
  - `third_party/`: progetti open source da cui si copia e si adatta, mai importati a runtime;
  - mappa dei progetti in `riuso/`.
