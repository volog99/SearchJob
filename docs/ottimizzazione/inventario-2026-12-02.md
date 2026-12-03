# Inventario qualità SearchJob — 02/12/2026

Misure su `main` 19e670c (Windows 11, Git Bash, uv, bun); il commit successivo e4c38d7 cambia solo `AGENTS.md`
e `docs/roadmap.md`. Gli output grezzi delle misure non sono conservati; si rifanno con i comandi indicati in ogni sezione.

Legenda: gravità **alta/media/bassa**, sforzo **S** (< 1 h), **M** (mezza giornata), **L** (più giorni).

---

## 1. Tipi (mypy)

**Misura**
- `uv run mypy searchjob`: **647 errori in 123 file**, contro una base di 644 (`backend/mypy-base.txt`).
- `uv run mypy searchjob tests`: 1273 errori in 271 file. I test non sono nel cricchetto.
- Errori per codice: no-untyped-call 222, no-untyped-def 144, type-arg 91, arg-type 29, unused-ignore 28,
  import-untyped 27, no-any-return 26, attr-defined 23, altri 57.
- Errori per modulo: documents 399, di cui **375 in `documents/mrz/`** (codice adattato da PassportEye); jobs 65,
  settings 36 (`settings/keys.py`), assistant 28, ai 27, applications 24.

**I «3 nuovi» non sono codice nuovo: dipendono dalla piattaforma.** Prova:
- `uv run mypy searchjob --platform linux` dà **644**, cioè la base esatta.
- Sulla piattaforma Windows (`win32`), il default, dà 647. La differenza (`diff` delle due uscite) è:
  - `ai/providers/claude_cli.py:108` `Module has no attribute "killpg"`. Il ramo è protetto da `if WINDOWS:`, una
    costante che mypy non sa leggere.
  - `core/keyguard.py:25` e `:26` `Unused "type: ignore"`. `ctypes.windll` esiste solo su Windows.

Il debito «mypy sopra la base» della roadmap, quindi, non esiste su Linux/CI. Su Windows rende `prepr.sh` sempre
rosso.

**Altri difetti del cricchetto**
- `scripts/mypy.sh:16` filtra le righe con `grep -E "^searchjob/"`. Su Windows mypy stampa `searchjob\...`, per cui
  l'elenco «Nuovi» esce sempre vuoto.
- `scripts/mypy.sh:2` dice «648 il 12/11/2026», mentre il file di base contiene 644.

**Errori non di stile da guardare** (pochi; il resto è rumore):
- `catalog/decisions.py:42`: manca l'argomento `status` di `CatalogDecision`. Viene assegnato alla riga dopo,
  quindi il comportamento è corretto, ma il tipo no.
- `assistant/devmode/worktree.py:171`: `check_worktree(path) or ...` usa il ritorno di una funzione che restituisce
  sempre `None`. Funziona solo perché la funzione solleva un'eccezione, e la logica è fuorviante.
- `profiles/manual.py:75,98` (`ModelMetaclass`) e `contacts/service.py:68` (confronto `list[str]` con `"[]"`).
- 21 errori `Library stubs not installed for "yaml"`: mancano gli stub di PyYAML.

**Gravità:** media. Il cricchetto rosso su Windows abitua a ignorarlo.

**Correzione**
- (a) `[tool.mypy] platform = "linux"` oppure `sys.platform != "win32"` al posto di `WINDOWS` nei due file. S.
- (b) `mypy.sh` normalizza `\` in `/` e la riga 2 dice il numero vero. S.
- (c) Override mypy per `searchjob.documents.mrz.*`: senza `disallow_untyped_defs`/`disallow_untyped_calls`, come
  si fa per il codice di terzi. La base passa da 644 a circa 270 e il cricchetto torna a dire qualcosa. S.
- (d) Gli stub `types-PyYAML` tolgono 21 errori. Sono una dipendenza nuova di sviluppo e serve l'ok dell'utente. S.

## 2. Lint

**Backend**
- `ruff check searchjob tests`: **0 errori** con la configurazione del progetto.
- Solo come misura, con le regole di complessità: 73 segnalazioni (PLR0913 44, C901 18, PLR0912 7, PLR0915 4).
- Le 5 funzioni più complesse (C901):

| Funzione | Complessità |
|---|---|
| `jobs/salary.py:114 net_monthly` | 19 |
| `ai/runner.py:277 run_role` | 18 |
| `jobs/search.py:134 _pipeline` | 17 |
| `applications/quick_apply.py:157 _run` | 17 |
| `obligations/journal.py:47 journal` / `cv/docx.py:17 render_docx` | 16 |

**Frontend: le fini riga su Windows.**
- `biome check` in sola lettura sul checkout Windows dà **425 errori, tutti di formato**.
- Con `--formatter-enabled=false` resta 1 warning. Con `biome format --line-ending=crlf .` gli errori sono 0.
  La causa è dimostrata: CRLF.
- Il meccanismo: `git config core.autocrlf = true` e `file vite.config.ts` → «with CRLF line terminators».
  `.gitattributes` fissa `eol=lf` solo per `*.sh` e `routeTree.gen.ts`, mentre biome si aspetta LF.
- Lo script `"lint"` (`frontend/package.json:9`) è `biome check --write --unsafe`: su Windows riscrive tutti i file.
  È già successo una volta: `rifacimento-grafica.md:19` riporta «ha riscritto i fine riga di 330 file».

**Altri numeri**
- 1 warning `suppressions/unused`: un `biome-ignore` inutile in `components/Notes/NotesEditor.tsx`.
- Lo schema di `biome.json` è 2.6.3, la CLI è 2.6.6.

**Gravità:** alta per i CRLF (lavoro su Windows dichiarato possibile in AGENTS.md); bassa per la complessità.

**Correzione**
- `.gitattributes` con `* text=auto eol=lf` (più le eccezioni `*.bat`/`*.ps1` già presenti) e una
  rinormalizzazione. S.
- Uno script `lint` di sola verifica (`biome check`) e uno `lint:fix` separato per le scritture. S.
- Complessità: spezzare `net_monthly`, `run_role` e `_pipeline` solo quando si tocca la zona. M.

## 3. Dimensione dei file

**Misura:** 4 file .py sopra 400 righe e 7 file .tsx sopra 300.

| File Python | Righe | | File TS/TSX | Righe |
|---|---|---|---|---|
| documents/mrz/image.py | 787 | | components/ui/sidebar.tsx (shadcn) | 759 |
| documents/mrz/text.py | 719 | | Settings/settingsFields.ts | 694 |
| documents/mrz/imageproc.py | 702 | | routes/_layout/obblighi.tsx | 515 |
| tests/api/routes/test_users.py | 566 | | routes/_layout/preferenze.tsx | 448 |
| ai/runner.py | 376 | | Settings/KeyRow.tsx | 352 |
| api/routes/contacts.py | 373 | | Jobs/JobsView.tsx | 338 |
| companies/outreach.py | 371 | | Common/CatalogPicker.tsx | 318 |
| jobs/search.py | 350 | | Jobs/JobDetail.tsx | 302 |

Altri file .py: core/tasks.py 322, tests/mail/test_replies.py 318, tests/jobs/test_search.py 309,
tests/dashboard/test_dashboard.py 308, jobs/find_sources.py 308, tests/ai/test_subscription.py 305,
agent_errors/service.py 296.

`mrz/` è codice di terzi adattato e `sidebar.tsx` è un componente di libreria: vanno tollerati.

**Gravità:** bassa. Il codice proprio è in genere sotto le 400 righe.

**Correzione**
- `obblighi.tsx` (515) e `preferenze.tsx` (448): estrarre le sezioni in `components/`, come le altre pagine. M.
- `settingsFields.ts` (694) è un elenco di dati: dividerlo per sezione. S.

## 4. Confini tra moduli

**Misura** (script di misura temporaneo; diventa un test nella tappa S4 del piano di stabilizzazione)
- **367 import** di file interni di un altro modulo. Esclusi `core`, `models`, `service`/`api`/`schemas` e il
  livello `api/`.
- Escluso anche `ai.runner`, che è l'interfaccia dichiarata: **216**.
- Coppie peggiori: applications→profiles 18, applications→cv 18, jobs→profiles 16, cv→profiles 14,
  companies→jobs 8.
- Interni più importati: `profiles.sheet` 40, `profiles.preferences` 18, `cv.fidelity` 15, `privacy.sanitize` 12,
  `contacts.ingest` 9.
- File peggiori: `companies/outreach.py` (10), `applications/forms/run.py` (10), `applications/quick_apply.py` (9),
  `companies/letter.py` (9), `mail/replies.py` (9).

**Causa:** la regola non è misurabile.
- I moduli centrali (ai, profiles, jobs, cv, applications, privacy, mail, documents) hanno `__init__.py` vuoto e
  nessun `service.py`, quindi non dichiarano nessuna interfaccia.
- Nessuno strumento la controlla (né import-linter, né un test).

**Gravità:** media, è un debito di architettura. Cambiare tutto è un lavoro L e rischioso.

**Correzione**
- Dichiarare come interfaccia pubblica i file già usati da tutti: `profiles.sheet`, `profiles.preferences`,
  `cv.fidelity`, `privacy.sanitize`. Annotarlo in `docs/architettura.md`. S.
- Un test che conta gli import incrociati e non li lascia crescere (cricchetto come mypy). S.
- Ridurre il numero zona per zona quando la si tocca. L, diluito.

## 5. Codice morto e residui

**Misura**
- TODO/FIXME/XXX/HACK nel codice proprio: **1**, `documents/mrz/image.py:410`, che è un commento di terzi.
- Funzioni mai citate altrove (euristica su tutto il repo, esclusi decoratori, test e mrz):
  - `companies/manual_queue.py:16 manual_items`
  - `documents/identity.py:123 read_mrz_image`

  Le altre 4 segnalate sono rotte FastAPI usate dal client generato.
- `print(` in produzione: `documents/mrz/__init__.py:11` (dentro la docstring, innocuo) e `jobs/backfill.py:34`
  (CLI, con `noqa`).
- Dipendenze frontend mai importate in `src`/`tests`: **`@radix-ui/react-radio-group`, `@radix-ui/react-scroll-area`**.
- Coesistono il pacchetto unico `radix-ui` (6 file) e 10 pacchetti `@radix-ui/react-*` separati (15 file):
  sono due copie della stessa libreria.
- Dipendenza Python di sviluppo `ty` (`backend/pyproject.toml:54`, con `[tool.ty.terminal]`): nessuno script la
  lancia.
- knip non è installato e non è stato provato.

**Gravità:** bassa.

**Correzione:** togliere le 2 funzioni, le 2 dipendenze radix e `ty`; portare i 6 import `radix-ui` sui pacchetti
`@radix-ui/*` (o il contrario, ma con una sola fonte). S.

## 6. Test

**Misura**
- `pytest -q -m "not browser"`: **1936 passed, 20 skipped, 23 deselected, 1 warning in 288 s**.
- **Un solo test pesa per il 34% della suite:** `tests/notifications/test_notifications.py::test_summary_email_only_when_enabled`
  dura 98,4 s.
  - Il test chiama `send_weekly_summaries(db)` tre volte su un DB di test condiviso che contiene i profili di tutti
    gli altri test (commento alla riga 109: «nel DB dei test ci sono altri profili»).
  - Causa precisa non verificata: va misurata con un profiler.
- Test lenti successivi: `cv/test_refresh.py::test_only_the_last_versions_are_kept` 15,4 s,
  `connectors/test_connectors.py::test_hostile_and_huge_results` 6,6 s,
  `assistant/test_devmode_rollback.py::test_avvio_script_syntax` 4,5 s.
- **DB di test condiviso e persistente:**
  - `tests/conftest.py:4` usa `sqlite:///./.test-searchjob.db` con fixture di sessione e `create_all`.
  - I dati si accumulano tra un test e l'altro, e due pytest nello stesso worktree si disturbano (già annotato in
    `miglioramento-fase-1.md:6`).
  - Lo schema viene da `create_all` e non dalle migrazioni (vedi 11).
- **Test saltati:**
  - 26 test di modalità sviluppatore (`assistant/test_devmode_{api,run,sandbox,worktree}.py`) richiedono `bwrap`,
    quindi non girano mai su Windows, la macchina dell'utente.
  - `test_devmode_sandbox.py:77` (importorskip `claude_agent_sdk`).
  - `jobs/test_sources_unified.py:126` (skip condizionale).
- **Rischio instabilità** (stessa famiglia dell'errore 292):
  - `applications/test_form_deadline.py:32-33`: una scadenza reale di 0,12 s, con `sleep(0.05)` per campo, e
    l'asserzione `0 < len(filled)`. Su una macchina lenta o carica il primo campo può già superare la scadenza.
  - `jobs/test_search.py:149-166`: due thread con un adattatore che dorme 0,5 s, e l'asserzione che uno resti
    «in_corso». Dipende da quanto si sovrappongono i thread.
  - `core/test_task_lanes.py:99`: un ciclo di attesa reale fino a 5 s, accettabile.
- **E2E** (non lanciati): restano 6 punti `if (await x.isVisible())` senza attesa, lo schema dell'errore 199:
  - `cv-studio.spec.ts:10`, `documents.spec.ts:10`, `obligations-sfl.spec.ts:10`
  - `profile-manual.spec.ts:9,75`, `profile-sheet.spec.ts:10`, `profile.spec.ts:9`

  Ci sono anche 2 `waitForTimeout` fissi in `notes.spec.ts:51,172`. La roadmap dice «alcuni E2E instabili» senza
  nominarli.
- `tsc --noEmit -p .` dà 95 errori, **tutti in `frontend/tests/`**: mancano i tipi `bun:test`, più 1 TS2345 in
  `velocita.test.tsx`. La build controlla solo `src` e passa.

**Gravità:** media (tempo di ogni ciclo e falsi rossi).

**Correzione**
- Isolare `send_weekly_summaries` al profilo del test, oppure capire perché impiega 98 s. S–M.
- Rendere deterministici i due test a tempo: orologio o scadenza iniettati, niente `sleep`. S.
- Sostituire i 6 `isVisible()` con un'attesa esplicita (`expect(...).toBeVisible()` o `waitFor`) e nominare in
  roadmap gli E2E instabili. S.
- `types` di bun nel tsconfig dei test. S.

## 7. Frontend: bundle e componenti

**Misura** (`bun run build`, uscita in `backend/searchjob/frontend/`): 148 file .js per **1,998 MB**.

| Pezzo | Dimensione | gzip |
|---|---|---|
| `NotesPanel` | **542,7 kB** | 185,9 kB |
| `index` | 259,8 kB | 82,9 kB |
| `form` | 129,8 kB | |
| `client` | 114,4 kB | |
| `link` | 59,8 kB | |
| `DataTable` | 55,4 kB | |

- `NotesPanel` supera la soglia di avviso di Vite (500 kB). È caricato in modo pigro (`routes/_layout.tsx:34`,
  `lazy`), ma contiene tiptap e l'evidenziatore.
- `any` espliciti: 1. `biome-ignore`: 5, di cui 1 inutile. `eslint-disable` e `@ts-ignore`: 0.

**Documenti incoerenti sul JS iniziale.** `docs/ottimizzazione/velocita-t4.md:38` dice: «Scelta dell'utente
(12/11/2026): si tiene axios… l'obiettivo dei 700 kB resta mancato di 33 kB e **la voce è chiusa**». Il debito
compare però ancora come aperto in `docs/roadmap.md` («Debiti noti»).

**Gravità:** bassa (app locale).

**Correzione**
- Allineare la roadmap alla decisione già presa. S.
- Verificare quali estensioni e linguaggi dell'evidenziatore entrano in `NotesPanel`. Spesso viene importato
  `lowlight` con tutti i linguaggi. M.

## 8. Sicurezza e privacy

**Misura**
- Nessun import diretto di SDK AI (anthropic/openai/…) fuori da `ai/`.
- Fuori da `ai/` i provider sono usati solo da `api/routes/ai_settings.py:13` (solo il tipo `ProviderError`).
- `ai/keycheck.py` chiama i provider direttamente per il test della chiave, senza dati dell'utente.
- `ai/runner.py:319-322` pseudonimizza payload e regole per i provider cloud e blocca le immagini.
- La modalità sviluppatore pseudonimizza il compito (`assistant/devmode/run.py:43`).
- Segreti nel codice: nessuno. L'unico `ghp_` è un dato finto in `tests/actions/test_messages.py:46`.
- `config.py:63-75` blocca `changethis`.
- Log con dati potenziali: `searchjob/utils.py:57` `logger.info(f"send email result: {response}")`. È ereditato
  dal template FastAPI e la risposta SMTP può contenere l'indirizzo del destinatario.

**Gravità:** bassa. Nessuna violazione trovata delle regole non negoziabili.

**Correzione:** loggare solo l'esito (`response.status_code`). S.

## 9. Documentazione

**Misura**
- Riferimenti a file in `AGENTS.md`, `docs/architettura.md`, `docs/*.md`, skill e comandi: nessuno rotto. Le 5
  segnalazioni dello script erano percorsi relativi validi.
- L'elenco dei moduli in `architettura.md` coincide con le cartelle reali (31).
- **Piani con stato incoerente.** Tutti i piani di fase già consegnati hanno le caselle aperte e nessuna riga di
  stato:

| Piano | Caselle aperte / chiuse |
|---|---|
| `2026-11-08-fase-1-…` | 122 / 0 |
| `fase-2` | 79 / 0 |
| `fase-3` | 69 / 0 |
| `fase-4` | 49 / 0 |
| `fase-5` | 47 / 0 |
| `fase-8` | 38 / 0 |
| `fase-6` | 26 / 0 |
| `rifacimento-grafica` | 50 aperte / 28 chiuse |

Un agente nuovo non sa cosa è fatto.

- **Debiti della roadmap sbagliati o superati:** mypy (punto 1, artefatto Windows) e JS iniziale (punto 7, voce
  chiusa dall'utente).
- **Script e istruzioni non portabili su Windows** (l'errore 291 non è stato applicato ovunque):
  - `scripts/mutate.sh:9` chiama `python3`.
  - La skill `searchjob-dev/SKILL.md:167` e gli usi in `scripts/merge_errori.py`, `token_audit.py`,
    `esco_download.py` e `fisco_download.py` dicono `python3`.
  - `scripts/e2e.sh:20` e `misure.sh:23` puntano di default a `/opt/pw-browsers/chromium`, un percorso del
    container cloud.
- `scripts/mypy.sh:2`: il numero della base è sbagliato (punto 1).

**Gravità:** media (ripresa del lavoro da un altro agente).

**Correzione**
- Una riga «Stato: eseguito (PR #…)» in cima a ogni piano chiuso. Le caselle non si spuntano a posteriori. S.
- Correggere la roadmap (due debiti). S.
- `py -3` o `${PYTHON:-python3}` negli script, e PW_CHROMIUM vuoto come default (Playwright usa il proprio). S.

## 10. Avvio Windows (`scripts/windows/avvia.ps1`, `scripts/setup_env.py`)

**Punti dove un errore viene nascosto** (famiglia dell'errore 290):

1. **`avvia.ps1:46-47`: un crash di `setup_env.py` sembra «interfaccia aggiornata».**
   - Il codice: `Py frontend-stale; if ($LASTEXITCODE -ne 0) { return }`.
   - `setup_env.py:187` restituisce 0 se l'interfaccia è da ricompilare e 1 se è aggiornata. Un'eccezione
     Python, o un comando sconosciuto (`setup_env.py:207` → 1), esce anch'essa con 1.
   - Risultato: la build salta in silenzio e resta la versione vecchia.
2. **`avvia.ps1:52-54`: una build fallita con una versione precedente presente produce solo un `Warn`.**
   - La riga dice «resta la versione precedente» ed è identica al meccanismo dell'errore 290.
   - `test_repo_names.py` ha tolto quella causa specifica, non il silenzio.
   - Non resta nessuna traccia visibile nell'app: l'errore 290 è rimasto invisibile per tre settimane.
3. **`avvia.ps1:184`: il codice d'uscita di `Py backup` non viene controllato.**
   - Se il backup fallisce (disco pieno, file bloccato da OneDrive), `alembic upgrade` parte lo stesso.
   - In caso di errore il messaggio alla riga 187 dice «i tuoi dati sono al sicuro in data\backup», che a quel
     punto può essere falso.
4. **`avvia.ps1:101`: il codice d'uscita di `Py env` (creazione di `.env`) non viene controllato.** L'errore
   riemerge più avanti con un messaggio meno chiaro.
5. **`avvia.ps1:104-111`: se `git fetch` fallisce, l'avvio non dice niente**, nemmeno che il controllo degli
   aggiornamenti non è stato fatto. Gravità bassa.

**Gravità:** alta per i punti 1–3 (dati e versione vecchia), bassa per il resto.

**Correzione**
- `frontend-stale` con codici distinti (0 aggiornata, 10 da ricompilare, altro = errore → `Fail`).
- Il backup fallito blocca l'aggiornamento del database.
- La build fallita scrive un segnale (`data/.interfaccia-errore`) che il backend mostra in un banner, invece del
  solo `Warn` nel terminale.
- Test in `tests/scripts/test_setup_env.py`.

Sforzo: M.

## 11. Database e migrazioni

**Misura**
- `alembic heads`: **una sola testa (0095)**. 95 file, tutti con `downgrade` non vuoto (nessun `pass` né
  `NotImplementedError`).
- **Nessun test esegue la catena completa delle migrazioni.**
  - I test creano lo schema con `SQLModel.metadata.create_all` (`tests/conftest.py:40-41`).
  - `scripts/mig.sh` prova up/down/up e `alembic check` solo sulla migrazione nuova.
  - Una deriva modello↔migrazioni, o un downgrade rotto di una migrazione vecchia, non viene vista dalla suite.
- **Chiavi esterne senza indice:** 26 su 73 non hanno `index=True`. La maggior parte è chiave primaria o univoca.
  Restano scoperte, per esempio:
  - `applications/models.py:31` `application.job_id`: c'è solo l'univoco (`profile_id`, `job_id`).
  - `jobs/models.py:96` `job.source_id`.
  - `contacts/models.py:21,42,43,56`.
  - `actions/models.py:20` `profile_id`.

  Con SQLite e i dati di una persona l'impatto è basso.

**Gravità:** media per il test delle migrazioni (protegge i dati reali dell'utente); bassa per gli indici.

**Correzione**
- Un test (marcato lento, dentro `check.sh`) che su un DB vuoto esegue `upgrade head` → `alembic check` →
  `downgrade base` → `upgrade head`. S–M.
- Indici solo dove una query lo dimostra (`EXPLAIN QUERY PLAN`). S.

---

## Interventi prioritari (beneficio/sforzo), raggruppati in PR

| # | Intervento | Gravità | Sforzo | PR |
|---|---|---|---|---|
| 1 | mypy: `platform = "linux"` (o `sys.platform`) e `mypy.sh` che legge i percorsi con `\`. Il cricchetto torna verde su Windows; base 644 | media | S | A |
| 2 | Override mypy per `documents/mrz/*` (codice di terzi): base da 644 a circa 270 | media | S | A |
| 3 | `.gitattributes` con `* text=auto eol=lf`, rinormalizzazione, script `lint` di sola verifica e `lint:fix` separato (425 falsi errori su Windows) | alta | S | B |
| 4 | `avvia.ps1`/`setup_env.py`: codici di uscita distinti per `frontend-stale`, backup fallito che blocca la migrazione, controllo di `Py env` | alta | M | C |
| 5 | Build dell'interfaccia fallita resa visibile nell'app (segnale in `data/` e banner), non solo `Warn` | alta | M | C |
| 6 | Test della catena completa delle migrazioni (up → check → down base → up) | media | S–M | D |
| 7 | `test_summary_email_only_when_enabled` (98 s, 34% della suite): limitarlo al profilo del test o correggere la lentezza | media | S–M | E |
| 8 | Test a tempo resi deterministici (`test_form_deadline`, `test_search` thread) | media | S | E |
| 9 | E2E: i 6 `if (await x.isVisible())` diventano attese esplicite; gli E2E instabili nominati in roadmap | media | S | F |
| 10 | Documenti: «Stato: eseguito» sui 7 piani di fase chiusi; roadmap con i debiti mypy e JS corretti | media | S | G |
| 11 | Script portabili: `python3` → `py -3`/variabile in `mutate.sh` e nella skill; nessun default `/opt/pw-browsers` | media | S | G |
| 12 | Pulizia: `manual_items`, `read_mrz_image`, `@radix-ui/react-radio-group`, `@radix-ui/react-scroll-area`, `ty`, una sola fonte radix, il `biome-ignore` inutile, il log SMTP in `utils.py:57` | bassa | S | H |
| 13 | Tipi `bun:test` nel tsconfig dei test (95 errori tsc tutti in `tests/`) | bassa | S | H |
| 14 | Confini tra moduli: interfacce dichiarate (`profiles.sheet`, `profiles.preferences`, `cv.fidelity`, `privacy.sanitize`) e test-cricchetto sui 216 import incrociati | media | S (+L diluito) | I |
| 15 | `NotesPanel` da 543 kB: controllare i linguaggi dell'evidenziatore e le estensioni tiptap importate | bassa | M | J |
| 16 | Bacheca (aggiunto il 03/12, errore 316): la scheda trascinata si sposta con `transform` dentro il contenitore che scorre e lo allarga (`scrollWidth` da 1404 a 2287 px), così l'auto-scorrimento di dnd-kit corre nel vuoto finché il puntatore resta vicino al bordo e il rilascio cade nella colonna sbagliata. Possibile correzione: `DragOverlay` (la scheda non cambia la larghezza) e fascia di auto-scorrimento più stretta | media | S | fatta in S5 parte A: `DragOverlay` e fascia del 10 %, E2E «trascinando verso il bordo la bacheca non si allarga» (errore 322) |

Tappe consigliate: A, B, C, D subito (i Windows e la sicurezza dei dati); poi E, F, G, H; I e J quando si toccano
le zone.

**Nota di ordine:** il worktree `.claude/worktrees/agent-a2c5f607148bb3e6f` (bloccato, ramo
`worktree-agent-a2c5f607148bb3e6f`) è stato creato per le misure e va rimosso insieme a quel ramo. Contiene
`.venv` e `node_modules`, nessuna modifica tracciata.
