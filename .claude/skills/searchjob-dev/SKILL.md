---
name: searchjob-dev
description: Use when starting, implementing or finishing any development task in the SearchJob repository (new feature, bugfix, new AI role, new job source adapter, new AI provider) to follow the project workflow and checklists.
---

# Sviluppo SearchJob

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
- [ ] Testo esterno (annunci, pagine, email) sempre passato da `sanitize_external` prima di `run_role`;
      i segnali trovati finiscono in `scam_flags`.
- [ ] `roles/<ruolo>/skills/*.md`: procedure lunghe, caricate solo quando servono.
- [ ] Eval in `backend/tests/evals/<ruolo>/` con casi attesi su dati finti.
- [ ] Test con il provider finto: niente token consumati.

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

## Checklist: nuovo provider AI
- [ ] Adattatore in `backend/searchjob/ai/providers/` che implementa
      `complete(messages, tools?, schema?)` e restituisce l'uso dei token.
- [ ] Voci in `catalog/models.yaml`: capacità, punteggi, prezzi.
- [ ] Verifica della connessione ("Verifica") ed elenco modelli.
- [ ] Gestione errori e limiti, che attiva il fallback.

## Script da usare (zero token di ragionamento)
- `scripts/sdd.sh start N` / `scripts/sdd.sh done N BASE -- <test>` / `scripts/sdd.sh note "Task N: Ruling: …"`
  (piano attivo in `.superpowers/sdd/ACTIVE`).
- `scripts/commit.sh "messaggio" [percorsi]`: commit con il trailer (da `.git/searchjob-trailer`) e push.
- `scripts/mig.sh 00NN nome`: nuova migrazione verificata (avvisa su NOT NULL senza default e FK senza nome).
- `scripts/mutate.sh <file> <originale> <mutato> -- <test>`; `scripts/outline.sh <file>`.
- `scripts/client.sh`: dopo ogni modifica alle API rigenera `openapi.json` e il client del frontend.
- `scripts/quick.sh` (senza i test `browser`), `scripts/check.sh` (tutto, E2E compresi).

## Durante la task (risparmio token)
- Dopo ogni modifica esegui `scripts/quick.sh`; mai la suite E2E completa a metà task.
- Prima di patchare un file già formattato, rileggi solo le righe da cambiare (dopo ruff/biome).
- Il comando di verifica del registro va senza pipe, perché il codice di uscita deve essere quello vero.
- Migrazioni: `DATABASE_URL=sqlite:///<tmp> uv run alembic upgrade head` poi
  `revision --autogenerate --rev-id 00NN`; dai un nome alle FK, `server_default` alle colonne NOT NULL
  nuove, prova up→down→up e `alembic check`.
- `scripts/check.sh` avvia da solo il backend su :8000 se serve (niente avvio manuale).
- Monkeypatch: nel codice usa `modulo.variabile` (es. `jsonld.limiter.wait`), mai `from modulo import variabile`,
  altrimenti il test non la sostituisce.
- Test di sicurezza/guardia: verificalo con una mutazione usando `scripts/mutate.sh <file> <originale> <mutato> -- <test>`
- `scripts/client.sh`: dopo ogni modifica alle API rigenera `openapi.json` e il client del frontend.
  (mai sed/git checkout a mano: ripristino non garantito).

## Fine milestone (prima della PR)
- Revisione leggera del diff della milestone (sicurezza tra utenti, privacy, termini d'uso).
- **Prova reale via API** sul server avviato (`SCHEDULE_SEARCH=false uv run fastapi run searchjob/main.py`):
  il flusso principale della milestone con dati serviti in locale (es. `python3 -m http.server` sulle fixture).
- Fixture "sporche": date senza fuso, campi mancanti o in più, errori lunghi.
- Formato esterno sconosciuto (snapshot, API, HTML)? Una prova veloce su un esempio reale prima del parser.
- Fixture HTML con `<meta charset="utf-8">`; i file temporanei con dati personali si cancellano in `finally`.
- Stato globale nei test (cache `lru_cache`, registri, DB condiviso) ripulito dal fixture che lo crea.

## Chiusura task
1. Test del modulo toccato verdi; poi la suite completa con `scripts/check.sh`. Le GitHub Actions
   sono disattivate: la verifica è sempre locale.
2. Verifica i casi limite: profilo vuoto, preferenze vuote, dati mancanti nell'annuncio.
3. Fai il commit, il push e apri la PR.
4. Fai il merge su `main` quando è verde e cancella il branch.
5. Se hai ripetuto a mano una procedura, aggiungila a questa skill o creane una nuova.
6. Errore commesso? Aggiungilo a `docs/ottimizzazione/errori.md` con la regola. Poi push subito.
