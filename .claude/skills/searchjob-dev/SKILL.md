---
name: searchjob-dev
description: Use when starting, implementing or finishing any development task in the SearchJob repository (new feature, bugfix, new AI role, new job source adapter, new AI provider) to follow the project workflow and checklists.
---

# Sviluppo SearchJob

## Richiesta nuova dell'utente (sempre, prima del codice)
1. Idee: esplora il codice (Explore) e fai le domande con opzioni (AskUserQuestion), una consigliata.
2. Spec in `docs/superpowers/specs/AAAA-MM-GG-<nome>-design.md` con le scelte dell'utente.
3. Ricerca di riuso (un subagente, solo lettura): `docs/riuso/AAAA-MM-GG-ricerca-<fase>.md` — dipendenze, file da
   copiare con licenza, solo idee, da non usare.
4. Piano a milestone (una PR ciascuna) e approvazione esplicita; nuove richieste a metà si aggiungono allo stesso piano.
5. Regole del check: niente modifiche al codice mentre `check.sh` gira; suite ferma → `uvx py-spy dump --pid`.

## Avvio task (sempre)
1. `git fetch origin main && git checkout -b <tipo>/<breve-nome> origin/main`
2. Rileggi `docs/ottimizzazione/errori.md` (errori già commessi e regole).
3. Trova la sezione dello spec che serve:
   `grep -n "^## \|^### " docs/superpowers/specs/2026-11-08-searchjob-design.md`
   e leggi solo quella.
4. Se esiste un piano della fase in `docs/superpowers/plans/`, segui il passo corrispondente.
5. Cerca il modulo nella mappa del riuso:
   `grep -n "<modulo>" docs/riuso/2026-11-08-progetti-open-source.md`.
   Parti dal file in `third_party/` indicato, invece di scrivere da zero.

## Checklist: portare un pezzo da third_party
- [ ] Leggi solo il file o la funzione indicata nella mappa.
- [ ] Portalo nel modulo SearchJob giusto, tradotto in Python o adattato all'italiano e allo
      schema JSON Resume esteso.
- [ ] Aggiungi in testa al file `# Adattato da <progetto>/<percorso>`.
- [ ] Togli tutto ciò che è legato a USA o Danimarca e tutto ciò che "sceglie la risposta più
      plausibile": l'AI non inventa mai.
- [ ] Scrivi i test con dati finti; nessuna dipendenza nuova senza motivo fondamentale.

## Checklist: nuovo ruolo AI
- [ ] `roles/<ruolo>/role.yaml`: nome, descrizione, requisiti (vision, tool_use, web_search,
      min_context), strumenti consentiti, schema di output, livello di qualità per categoria.
- [ ] `roles/<ruolo>/system.md`: compito, regola di fedeltà, formato di output.
- [ ] Ruolo chiamato in massa (lotti, classificazioni)? `requirements.level: economico` nel role.yaml.
- [ ] Testo esterno prima di `run_role`: un annuncio passa da `jobs.clean.posting_for_ai(job.data)` (ripulito,
      senza contatti dell'azienda), un testo libero da `jobs.clean.clean_text`, l'HTML di una pagina da
      `privacy.sanitize.strip_hidden`; mai `job.data` o `model_dump()` grezzi. I segnali trovati finiscono in
      `scam_flags`. Test: `tests/fakes/hostile.py` (`HOSTILE`, `leaks(fake.calls) == []`).
- [ ] `roles/<ruolo>/skills/*.md`: procedure lunghe, caricate solo quando servono.
- [ ] Eval in `backend/tests/evals/<ruolo>/` con casi attesi su dati finti.
- [ ] Test con il provider finto: niente token consumati.
- [ ] Un ruolo nuovo cambia due test che contano e ordinano i ruoli (`test_role_labels.py`,
      `test_ai_roles_configs.py`): aggiornali nella stessa PR.
- [ ] Il testo prodotto parla dell'utente? `check_fidelity`; i fatti dati dall'utente (risposte) si
      aggiungono alla scheda di confronto solo per la verifica, e i numeri devono comparire nei fatti.
- [ ] Immagini all'AI: `run_role(..., images=[...], data=Data.<..._IMAGE>)` (senza `data` di tipo immagine:
      `ValueError`); dove può andare lo decide solo `privacy.destination.route` (spec Provider AI liberi §4):
      locandine `PUBLIC_IMAGE`, foto dei documenti `PERSONAL_IMAGE` o `IDENTITY_IMAGE` (al cloud parte solo il testo
      senza conferma). `ConsentRequired` lo gestisce chi ha il documento, mai un `except` generico.

## Checklist: nuova fonte annunci
- [ ] Adattatore `class XAdapter: kind = "x"` in `backend/searchjob/jobs/sources/<nome>.py` con
      `fetch(source, query, *, client) -> list[RawJob]`; aggiungi `"x"` a `SourceKind` (`sources/base.py`)
      e registralo in `_register_builtin()` (`sources/__init__.py`).
- [ ] Riusa `html_text`, `search_terms` (`sources/base.py`) e per le pagine web `limiter.wait(url)` +
      `fetch_page(url, client, robots_cache)` (robots.txt e 1 richiesta ogni 2 s per dominio).
- [ ] `external_id = "<portale>:<id>"`; niente corpo email o dati personali in `raw`; nessun dato stimato
      (es. stipendio "predicted") preso come vero.
- [ ] Errori: solleva un messaggio in italiano senza segreti; `fetch_source` marca la fonte "errore".
- [ ] Test con fixture in `tests/fixtures/` e `respx` (o `httpx.MockTransport`) per le API: niente rete.
- [ ] Credenziali solo dalla cassaforte; account e fonti sempre del proprietario del profilo.
- [ ] Prima di scrivere il parser: scarica 1–2 pagine o file **reali** con `curl` (uscita ridotta) e
      ricava le fixture da lì, tolti i dati personali (regola 48). Controlla robots.txt: i `Disallow`
      con `*` vanno copiati nei dati della fonte, perché robotparser non li capisce.
- [ ] Fonte predefinita? Aggiungi il tipo a `DEFAULT_SOURCES` e a `DEFAULT_KINDS_SQL` con una migrazione
      scritta a mano dell'indice unico, e aggiorna i due test che elencano le fonti predefinite.
- [ ] Letture limitate per giro (es. `MAX_DETAILS`) e id già visti in `source.config["visti"]`.
- [ ] «Spenta di serie» = in `DEFAULT_SOURCES` con stato `disattiva` (aggiorna i due test che le elencano).
- [ ] Bacheche mondiali: filtri di `sources/remote_common.py` (Italia/Europa, lingua, ruoli); link e citazione
      della fonte in `raw["attribution"]` se i termini lo chiedono.

## Checklist: prima di una funzione che parla con l'AI
- [ ] L'annuncio passa da `jobs.clean.posting_for_ai()` (ripulito, senza contatti dell'azienda): mai `job.data` grezzo.
- [ ] Il resto del testo passa da `privacy.pseudonymize()` (lo fa `run_role` verso il cloud) e `data=` dice che
      cosa parte: identità (`IDENTITY_TEXT`, `IDENTITY_IMAGE`) al cloud solo con la conferma dell'utente, ogni volta
      (`privacy.consent_tokens`, gettone monouso in memoria, mai nel `Task.payload`); righe MRZ mai al cloud.
- [ ] Prima chiedersi se serve l'AI: regole locali, FTS5 (`quicksearch`) o affinità locale (`affinity`) costano zero
      token. Il prefiltro `affinity` (spento di serie) toglie al Valutatore gli annunci poco affini.
- [ ] Nei test: provider finto (`tests/fakes/fake_provider.py`) con risposte che rispettano l'`output_schema`
      del ruolo (regola 240); codificatore finto per l'affinità (`tests/fakes/fake_encoder.py`).

## Checklist: dati del frontend (cache e richieste)
- [ ] Chiavi di cache solo da `lib/queryKeys.ts`: `K.<ambito>`, `profileKey(id, …)`, `PROFILES_KEY`; dopo una
      modifica al profilo `refreshProfile()`. Un test vieta le chiavi scritte a mano.
- [ ] Dati validi 30 s (`staleTime` globale): niente rilettura al cambio di pagina; dopo una modifica si invalida.
- [ ] Riletture a intervallo solo mentre lavora qualcosa: `refetchInterval: useBusyPoll(ms)`.
- [ ] Ricerca nei campi: `useDebounced(q)` + `placeholderData: keepPreviousData`.
- [ ] Componenti pesanti o aperti di rado con `lazy()`; nei file di rotta niente schemi zod a livello di modulo
      (finiscono nell'ingresso, regola 247).
- [ ] Tabelle con `DataTable` (`listBelow`, `pageSize`, `onRowClick`); un elenco da scorrere tutto passa `pageSize`.

## Checklist: dati sensibili e AI
- [ ] Nessun dato di terzi (contatti, referenti) né dato sensibile (L. 68/99, sostegni al reddito) nei
      payload: `strip_contacts`, `Preferences.for_ai()`, dati cifrati con `vault.put_secret`.
- [ ] Un test con il provider finto che cerca il dato nel payload (`json.dumps(fake.calls)`).
- [ ] Un ruolo con un compito nuovo: campo facoltativo nello schema di output e una skill dedicata
      (lo schema di un ruolo è uno solo).
- [ ] Documenti riservati: `documents.models.SENSITIVE` (solo identità; la Salute si analizza col testo
      pseudonimizzato) non va mai ai ruoli automatici; il riconoscimento avviene sul PC prima di ogni invio
      (`documents.consent.sensitivity`: identità o «nel dubbio») e senza conferma lo stato è `da_confermare`.
      Una categoria riservata nuova: `grep` di tutti i filtri su `"identita"` e un test «mai al cloud senza
      conferma» per ognuno (regola 154).

## Checklist: nuova pagina o route
- [ ] File in `frontend/src/routes/_layout/`, poi `bunx vite build` una volta per rigenerare
      `routeTree.gen.ts` (regola 54), poi `bun run build`.
- [ ] Voce nella barra laterale; per cambiare una route esistente cerca negli E2E `goto("/…")` e i
      `getByTestId` della pagina vecchia (regola 56).
- [ ] Modelli Pydantic delle API con nomi unici (prefisso del modulo), altrimenti il client generato
      li confonde (regola 53).
- [ ] E2E con le API simulate (`page.route`): niente dati nel DB di sviluppo.
- [ ] Kit comune (Fase 10 F): conferme con `useConfirm()` (mai `window.confirm`), errori con
      `errorText()` di `@/lib/errorText`, liste vuote con `EmptyState`, interruttori con `Switch`,
      colori con i token (`text-warning`, `bg-success-soft`…, mai esadecimali), dettagli tecnici
      (token, nomi interni) dentro `<Technical>`; negli E2E `withExpert(page)` li accende.
- [ ] Helper del frontend (Qualità T3): chiavi di cache solo da `@/lib/queryKeys` (`profileKey`, `PROFILES_KEY`,
      `refreshProfile` dopo ogni modifica al profilo); bozze con `keepDraft`/`createRevision` di `@/lib/drafts`;
      scaricamenti con `runDownload` di `@/lib/download`; date con `formatDate`, `romeDay`, `romeInputValue`/
      `romeInputToIso` di `@/lib/dates` (mai `toLocaleDateString` né `toISOString().slice(0, 10)`); pulsanti che
      inviano un'azione con `disabled={x.isPending}`; letture che possono fallire con `QueryState`.
- [ ] Dopo `bun run lint:fix` ricontrolla gli effetti: Biome toglie le dipendenze che il corpo non legge (regola 243).

## Checklist: migrazione
- [ ] `scripts/mig.sh NNNN nome`, poi `server_default` per ogni colonna NOT NULL e nome esplicito per
      ogni vincolo; `alembic upgrade head`, `downgrade -1` e di nuovo `upgrade head`.
- [ ] Tabella nuova: controlla che il nome non esista già (es. `proposal`).

## Checklist: lavoro in background (task)
- [ ] Fasi per la barra: `tasks.report(percentuale, "Fase leggibile")` nei punti lenti (spec Fase 9 §5b).
- [ ] `report`, `tasks.submit` e `submit_debounced` scrivono con una sessione propria: chiamali solo dopo il
      `commit()` del lavoro, mai con scritture aperte (errori 148–149: SQLite aspetta 30 s).
- [ ] Un test che dura molto più del solito è quasi sempre un blocco SQLite: cercalo prima di andare avanti.
- [ ] Anche nei rami d'errore (`except`) si fa `commit()` prima di `report` (errore 152).
- [ ] Test: dentro il finto della chiamata esterna (AI, rete) `tests/utils/locks.write_lock_free()` deve dare True.
- [ ] Casella email del profilo: sempre `applications.accounts.pick_account`; «oggi» e «mese» con `core.clock` (`day_start`, `month_start`, `local_date`).
- [ ] Titoli delle notifiche con l'oggetto (nome del documento, annuncio…): `notify` non ripete un titolo uguale
      nelle 24 ore (errore 153).
- [ ] Chiamate AI automatiche (non da un clic): dentro `runner.automatic()`, così contano nel tetto mensile.

## Checklist: nuovo provider AI
- [ ] Adattatore in `backend/searchjob/ai/providers/` che implementa
      `complete(messages, tools?, schema?)` e restituisce l'uso dei token.
- [ ] Voci in `catalog/models.yaml`: capacità, punteggi, prezzi.
- [ ] Verifica della connessione ("Verifica") ed elenco modelli.
- [ ] Gestione errori e limiti, che attiva il fallback.
- [ ] Provider a programma esterno o abbonamento (modello: `providers/claude_cli.py`, `ai/subscription.py`):
      niente shell, ambiente da elenco consentito, prompt su stdin, timeout, errori fissi in italiano;
      `tipo: abbonamento` nel catalogo, `owner_id` dell'admin e router filtrato per proprietario;
      test solo con sottoprocesso finto (mai il programma vero).

## Checklist: moduli che si salvano da soli
- [ ] `hooks/useAutosave` (uno alla volta, «Salvato» solo dopo il server, invio di ciò che resta all'uscita) e
      `components/Common/SaveStatus` per lo stato; niente nuova lettura dei dati mentre si scrive.
- [ ] Un valore non valido (es. minimo oltre il massimo) blocca il salvataggio e lo dice.
- [ ] Caselle e interruttori cambiano subito sullo schermo (stato locale), poi si salvano.
- [ ] Un pulsante AI al clic mostra la stima con `<AiCost aiRole=…/>` o `useAiCost`.

## Checklist: sicurezza delle rotte
- [ ] Ciò che è unico per tutta l'installazione (cassaforte, impostazioni, registrazione) si cambia solo con `AdminUser`.
- [ ] Ogni dato di un profilo si legge e si scrive dopo `get_owned_profile` (404 per gli altri utenti), con un test
      con un secondo utente (regola 15).
- [ ] Tentativi su una password: `core.throttle.Attempts` (attesa che raddoppia), controllata prima del calcolo costoso.
- [ ] Il browser automatico apre pagine solo dopo `webpolicy.guard_requests(page, url)`; le letture HTTP passano da
      `webpolicy.safe_get`; un controllo di link riusa `jobs.search.link_dead` (morto solo con 404/410).
- [ ] Eliminare un utente o un profilo: file e segreti non vanno via in CASCADE (`profiles.delete.owner_cleanup`).
- [ ] Nei test che cambiano password o permessi si usa un utente creato apposta, mai i fixture condivisi.

## Script da usare (zero token di ragionamento)
- Prima di ogni PR: `git fetch origin main && git merge FETCH_HEAD` (altre sessioni lavorano su `main`). Un
  conflitto su `errori.md` (vecchio flusso) si risolve con `python3 -I scripts/merge_errori.py` (rinumera le nostre).
- Chiusura di un blocco: `python3 -I scripts/riunisci_errori.py` (su Windows `py -3 -I`) accoda e numera in
  `errori.md` le voci dei file `errori-<tappa>.md` e li cancella; token per tappa con `scripts/token_audit.py`.
- `scripts/sdd.sh start N` / `scripts/sdd.sh done N BASE -- <test>` / `scripts/sdd.sh note "Task N: Ruling: …"`
  (piano attivo in `.superpowers/sdd/ACTIVE`).
- `scripts/commit.sh "messaggio" [percorsi]`: commit con il trailer (da `.git/searchjob-trailer`) e push.
- `scripts/mig.sh 00NN nome`: nuova migrazione verificata (avvisa su NOT NULL senza default e FK senza nome).
- `scripts/mutate.sh <file> <originale> <mutato> -- <test>`; `scripts/outline.sh <file>`.
- `scripts/client.sh`: dopo ogni modifica alle API rigenera `openapi.json` e il client del frontend.
- `scripts/quick.sh` (senza i test `browser`), `scripts/check.sh` (tutto, E2E compresi).
- `scripts/prepr.sh`: prima della PR, niente residui di debug nel diff, e `scripts/mypy.sh`: gli errori di tipo non
  crescono rispetto a `backend/mypy-base.txt` (codice nuovo pulito; se scendono, `--aggiorna`).
- `scripts/misure.sh`: velocità (JS del primo caricamento, richieste a pagina ferma e al ritorno);
  `SCRIPT=scatti.mjs PAGES=/a,/b WIDTHS=390,1024 scripts/misure.sh`: schermate e scorrimenti orizzontali.
- `scripts/pr-stato.sh <n>`: una riga con head, mergeable e controlli verdi/rossi/in corso della PR.
- `scripts/unisci-tappa.sh <n>`: unisce (squash) solo con 8 controlli su 8 verdi (PR di soli documenti: job pesanti
  saltati e «Documenti» verde), poi `pull --ff-only` di main e pulizia di worktree `agent-*` e branch locali già uniti
  (dal checkout principale). Un solo controllo rosso: un rilancio, e il test va in `docs/ottimizzazione/instabili.md`
  (PR «Registro dei test instabili», da unire con lo stesso script).
- CI per tipo di modifica: una PR che tocca solo `docs/**`, `.claude/**` o `.md` fuori dalle cartelle dell'app
  (`scripts/controlli_pr.py`) esegue solo i controlli dei documenti (prima: 6-20 minuti di CI completa).
- Agenti standard in `.claude/agents/`: `esecutore-tappa`, `revisore-pr`, `ricercatore-riuso`.
- Con una pipe prima di `&&` (`quick.sh | tail && commit.sh`) si scrive `set -o pipefail;` (regola 257).

## Durante la task (risparmio token)
- Dopo ogni modifica esegui `scripts/quick.sh`; mai la suite E2E completa a metà task.
- Prima di patchare un file già formattato, rileggi solo le righe da cambiare (dopo ruff/biome).
- `bun run lint` verifica soltanto; `bun run lint:fix` (`--write --unsafe`) scrive e può togliere gli
  `!important` (regola 222): dopo, diff dei soli file toccati. Dal 02/12/2026 il repo è LF ovunque
  (`.gitattributes`), quindi biome non vede più CRLF; un checkout vecchio si sistema con `scripts/fine-riga.py`.
- Test unitari del frontend: `bun run test:unit` (ordine casuale; un rosso si riproduce con `--seed=N`). Il DOM
  si registra nel preload di `bunfig.toml`, mai a metà file (errore 293).
- E2E in blocchi con uno script che salva il log su file e stampa solo le righe `N) …` e il riepilogo.
- Prima di simulare un errore con `page.route`, leggi l'URL vero in `src/client/sdk.gen.ts` (regola 226),
  sempre con `grep -o` o `| cut -c1-200`: il file ha righe da 20 KB (regola 228).
- Se togli un testo visibile, `grep -rn "<testo>" frontend/tests` nello stesso commit (regola 227).
- Il comando di verifica del registro va senza pipe, perché il codice di uscita deve essere quello vero.
- Migrazioni: `DATABASE_URL=sqlite:///<tmp> uv run alembic upgrade head` poi
  `revision --autogenerate --rev-id 00NN`; dai un nome alle FK, `server_default` alle colonne NOT NULL
  nuove, prova up→down→up e `alembic check`.
- `scripts/check.sh` avvia da solo il backend su :8000 se serve (niente avvio manuale).
- Monkeypatch: nel codice usa `modulo.variabile` (es. `jsonld.limiter.wait`), mai `from modulo import variabile`,
  altrimenti il test non la sostituisce.
- Test di sicurezza/guardia: verificalo con una mutazione usando `scripts/mutate.sh <file> <originale> <mutato> -- <test>`
  (mai sed/git checkout a mano: ripristino non garantito). Una guardia di sicurezza o privacy nuova va anche in
  `GUARDS` di `scripts/mutazioni.py`, che `check.sh` esegue a ogni PR.
- `scripts/client.sh`: dopo ogni modifica alle API rigenera `openapi.json` e il client del frontend.

## Errori trovati dalla revisione finale della Fase 5 (regole 57–61)
- Orari e giorni per l'utente: sempre `ZoneInfo("Europe/Rome")`, test d'inverno e d'estate.
- Regole su testo libero: campo giusto (azienda, mittente esatto, testo non citato), `\b`, test negativo realistico.
- Divieti di lettura solo in `fetch_response` (punto unico); URL dall'AI restano sul sito confermato.
- Annulla ripristina solo la chiave toccata; ogni azione controlla lo stato atteso (doppio clic).
- Pagine di riepilogo: test che conta le query con decine di righe.
- Revisione finale con diff > 300 KB: un revisore per modulo, in parallelo.

## Errori della Fase 6 (regole 62–64)
- Stati di salvataggio: «Salvato» solo dopo la risposta del server; scrivendo → «Salvataggio…».
- Hook che salvano: un salvataggio alla volta, ultimo id valido, nella pulizia si invia ciò che è in attesa.
- E2E su una risorsa unica del profilo (foglio appunti): `test.describe.configure({ mode: "serial" })`.
- E2E che non salva: guarda `/tmp/searchjob-e2e-api.log` (c'è il PUT?).
- Prima di `check.sh`: `uv run ruff check --fix` (import) o `scripts/quick.sh`.
- Milestone piccole: una PR sola per due milestone (ogni PR costa ~12k token di notifiche).

## Fine milestone (prima della PR)
- `scripts/prepr.sh`: niente residui di debug nel diff; il rapporto si confronta con `git diff --stat`.
- Regole di stop, prove e token: `docs/ottimizzazione/processo-di-lavoro.md`.
- Revisione leggera del diff della milestone (sicurezza tra utenti, privacy, termini d'uso).
- **Prova reale via API** sul server avviato (`SCHEDULE_SEARCH=false uv run fastapi run searchjob/main.py`):
  il flusso principale della milestone con dati serviti in locale (es. `python3 -m http.server` sulle fixture).
- Fixture "sporche": date senza fuso, campi mancanti o in più, errori lunghi.
- Formato esterno sconosciuto (snapshot, API, HTML)? Una prova veloce su un esempio reale prima del parser.
- Fixture HTML con `<meta charset="utf-8">`; i file temporanei con dati personali si cancellano in `finally`.
- Stato globale nei test (cache `lru_cache`, registri, DB condiviso) ripulito dal fixture che lo crea.
- **Autorevisione con le domande della revisione indipendente** (estrazione locale, 04/12/2026: 5 giri correttivi
  su 4 tappe, ~260k token di correzioni), prima di aprire la PR:
  - ogni dato che una verifica calcola e un passo dopo usa (pagina, motivo, stato) si salva, non si ricalcola;
  - un'opzione nuova si prova su ogni stato della fonte o del record (attiva, in pausa, `da_aggiornare`, ripiego,
    proposta), anche quelli in cui oggi «non serve»;
  - un errore su un elemento di un giro (un sito, una pagina) resta su quell'elemento e il giro arriva al salvataggio;
  - ogni dato verso l'AI dichiara `data=` e passa da `privacy.destination.route` (nessun filtro a mano sulla
    catena; `local_models_only` solo per ragioni tecniche, test AST); provato con un provider cloud finto e con
    profilo, preferenze e scelta iniziale vuoti;
  - un dato riservato resta protetto anche negli stati intermedi (in attesa di conferma, errore, «Riprova», dopo un
    riavvio) e ogni dato nuovo salvato (colonna, file, cartella) si cancella con il profilo e con l'utente
    (provider AI liberi, 05/12/2026: P1, P4, J5, J6 corretti dopo la revisione);
  - un riconoscitore (identità, annuncio, sito) ha anche il test del falso positivo: un input innocuo che gli
    somiglia (CV corto con «patente», lista di fornitori del banner dei cookie: P4, J7-bis);
  - le deviazioni dallo spec si scrivono nella descrizione della PR, non si scoprono in revisione.

## Chiusura task
1. Test del modulo toccato e lint dei file toccati in locale; la suite completa (`check.sh`, `prepr.sh`, E2E) la
   esegue GitHub Actions su ogni PR (8 controlli, AGENTS.md «Ogni task» punto 3).
2. Verifica i casi limite: profilo vuoto, preferenze vuote, dati mancanti nell'annuncio.
3. Fai il commit, il push e apri la PR con la bozza in `pr-<tappa>.md` (mai un nome comune come `pr.md`: la cartella
   temporanea è condivisa tra i subagent) e `gh pr create --body-file`; controlla con `gh pr view <n> --json body`.
4. Fai il merge su `main` quando è verde e cancella il branch.
5. Se hai ripetuto a mano una procedura, aggiungila a questa skill o creane una nuova.
6. Errore commesso? Aggiungilo a `docs/ottimizzazione/errori-<tappa>.md` (stesse colonne di `errori.md`, numero
   libero) o alla descrizione della PR, con la gravità (Banale, Medio, Grave, Critico) e la regola. Poi push subito.
   `errori.md` lo tocca solo la PR di chiusura del blocco (`scripts/riunisci_errori.py`).
