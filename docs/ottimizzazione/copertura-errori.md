# Copertura degli errori (E1, 05/12/2026)

Piano: `docs/superpowers/plans/2026-12-05-errori-mai-piu.md`. Misura: `py -3 -I scripts/copertura_errori.py`.

## Misura prima

- 551 voci: 111 (20%) citano un controllo che esiste nel repo, 440 sono solo scritte (Banale 225, Medio 209, Grave 6, Critico 0).
- La stima iniziale (circa 306) era a parole chiave: 128 voci dicono «un test» senza dire quale.
- Conta solo ciò che gira da sé (CI, `check.sh`, hook, test, lint, agenti): 41 voci citano solo una procedura manuale (`mutate.sh`, `commit.sh`, …) e restano scritte.
- Le 6 righe con `|` risultano già protette con `\|`: nessuna correzione a `errori.md`.
- Citazioni a cose inesistenti (`--inesistenti`): voce 154 (test citato che non c’è, da sistemare), voce 192 (`start.sh`).

## Dopo E2 (05/12/2026)

581 voci: automatiche 120 → **166** (29%), scritte 461 → 415; Grave solo scritti 6 → **0**. Coperte 46: i 6 Grave, le
25 di «Bash e Stop» e 15 delle 18 di «Python» più 597 e 652 con i test già presenti.

| Controllo | Voci | Che cosa **non** vede |
|---|---|---|
| `scripts/mutazioni.py` (in `check.sh`) | 8, 48, 642 | Solo le guardie in `GUARDS`: una nuova va aggiunta (la chiede `revisore-pr`). 48: solo la soglia di esenzione; «fixture inventata su un formato esterno» resta giudizio |
| `backend/tests/jsonguard.py` | 10 | Solo i percorsi che i test eseguono; solo colonne JSON (un contatore assegnato viene salvato) |
| `frontend/tests/unit/ricerca-ritardata.test.ts` | 104 | Un ritardo scritto a mano, senza `useDebounced` o `useDeferredValue` |
| `.claude/hooks/bash_guard.py` | 30, 90, 192, 228, 230, 256, 257, 291, 295, 330, 370, 372, 391, 399, 577, 601, 614, 617, 624, 626, 646, 655 | Solo Claude Code e solo lo strumento Bash; comandi dentro file `.sh`; pipe senza un commit nello stesso comando; 291: la scrittura con `\`, non `python3` assente |
| `.claude/hooks/stop_guard.py` | 11, 124, 389, 470, 536, 553, 618, 640 | Solo la fine del turno della sessione principale; avvisa una volta; 124: solo file nella radice |
| `test_error_rules_tests.py` | 47, 176, 472, 480 | 47: solo `Thread` e `Timer`; 472: solo `monkeypatch.setattr` su moduli del progetto; 480: solo testi scritti nel codice |
| Test già presenti, `ARG001`, `mypy.sh`, `commit.sh` provato | 13, 29, 263, 411, 481, 597, 652 | 652: stesso `mtime` e stessa dimensione (limite scritto in `files.py`) |

Restano scritte nelle due categorie: **5** (il `from x import y` che sostituisce un nome locale non si vede dal bersaglio
del monkeypatch) e **627** (provare un lint nuovo su codice vero è un passo di giudizio).

## Dopo E3 (05/12/2026)

581 voci: automatiche 166 → **220** (38%), scritte 415 → 361; Grave e Critico solo scritti 0. Coperte 54 delle voci
delle otto categorie di E3.

| Controllo | Voci | Che cosa **non** vede |
|---|---|---|
| `frontend/tests/unit/regole-vietati.test.ts` | 54, 87, 123, 134, 164, 191, 206, 207, 222, 226, 243, 247, 321, 393, 533, 568, 610 | Si leggono testi, non tipi. 191: solo valori sentinella `__x__`; 226: solo `route` con `**/api/…` scritto come testo |
| `scripts/e2e-schemi.sh` | 50, 135, 199, 306, 315, 319, 632 | 135: solo `getByText` di una parola fino a 10 caratteri; eccezione con «e2e-schemi: ok» |
| `test_error_rules_repo.py` | 71, 85, 86, 115, 128, 161, 184, 282, 289, 294, 303, 314, 350, 423, 424, 557 | 424: tiene spenta la traccia, non misura altri strumenti di diagnosi |
| `test_error_rules_tests.py`, `test_error_rules_code.py` | 31, 80, 305, 386, 531 | 386: solo `except` generici e di libreria |
| Hook su Bash | 78 | `ruff format` lanciato dentro uno script |
| Test già presenti | 165, 367, 375, 376, 403, 416, 520, 546 | Solo il caso provato |

Restano scritte: **117** e **205** (formati di `Intl` nel runtime dei test: li vede solo il test che fallisce), **244**
e **412** (li ferma già `tsc`, nessun controllo dedicato), **300** (`check()` lecito o no dipende dal server), **56**,
**84**, **227** (testi e selettori orfani: troppi falsi positivi), **35** (significato dell'orario), **183** (nomi fissi
nel database condiviso), **422** (sorteggio nascosto in un hash), **649** (voce con più regole di giudizio).

Difetti veri trovati e corretti: testo grezzo dell'eccezione in sette messaggi del backend (anche la traccia in
`task.error`), sei date del server mostrate senza `lib/dates`, suffissi casuali corti e due «adesso» al caricamento
nei test, `--unsafe` in `lint:fix`, tre cartelle generate non escluse da biome.

## Dopo E4 (05/12/2026)

581 voci: automatiche 220 → **248** (43%), scritte 361 → 333; Grave e Critico solo scritti 0.

| Controllo | Voci | Che cosa **non** vede |
|---|---|---|
| `backend/tests/test_error_rules_contracts.py` | 4, 25, 53, 72, 88, 91, 188, 267, 297, 302, 384, 401, 628 | 25: non giudica la cancellazione; 53: il doppione `StatusIn`, già presente, è l'unica eccezione; 267: non vede `**dati`; 628: basta un test che manda file a quell'indirizzo |
| Test e script già presenti | 174, 313, 362, 368, 373, 394, 395, 396, 410, 543, 554, 583, 585, 596, 605 | Solo il caso provato (585: il JSON profondo, non il tempo per pagina) |

Restano scritte:

- **Contratti:** 240 e 647 (le risposte finte non valide sono volute in molti test: un controllo darebbe falsi
  positivi), 643 (lo stato si scrive anche con costanti e tuple: l'AST non li trova tutti).
- **Stato condiviso e ordine** (6, 7, 28, 37, 42, 138, 140, 232, 238, 239, 265, 292, 534, 567, 644, 645): nessun
  controllo aggiunto. Misura dei job del backend: Linux 5 min, Windows 9 min. Un giro in ordine inverso costa 0 minuti
  se sostituisce l'ordine di uno dei due sistemi, ma con `-n auto --dist loadfile` quali file condividono un processo
  dipende dai tempi: l'errore originale non si riproduce a comando e i rossi sarebbero casuali. Un job in serie
  aggiuntivo o ogni file da solo costa almeno 5-25 minuti per PR. Non ragionevole.
- **Mobile** (158, 160, 162, 190, 219, 225, 272): lavoro mobile sospeso dall'utente dal 03/12/2026.

Il resto è giudizio ed è raggruppato nelle lezioni per area (`docs/ottimizzazione/lezioni/`, massimo 15 righe per file,
imposto da `backend/tests/scripts/test_lezioni.py`).

## Quanto si può coprire

Con i controlli proposti: al massimo **128** voci in più (stima del classificatore, da confermare tappa per tappa con un test che fallisce sull’errore originale). **232** voci sono giudizio e vanno nelle lezioni per area.

Categorie fatte da un modello piccolo (Haiku): nessuna voce manca o è doppia (verificato), ma l’assegnazione voce per voce non è stata riletta.

## Grave solo scritti in E1 (coperti in E2)

- 8 e 642: guardia verificata solo con `mutate.sh`, che nessuno esegue da sé.
- 10: errori persi su un oggetto scaduto dopo un commit (oggi dichiarato non automatizzabile).
- 30: commit con un test rosso nascosto da una pipe (hook Bash).
- 48: fixture inventata su un formato esterno (giudizio).
- 104: selettore con query ritardata che smonta i figli (oggi solo in checklist).

«Grave e Critico al 100%» richiede un controllo vero per ciascuno dei sei, in E2.

## Categorie

| Categoria | Voci | Coperte | Controllo proposto | Tipo | Costo | Restano scritte (motivo) |
|---|---|---|---|---|---|---|
| Contratti: schema, modelli, migrazioni, fonti, parser di terzi | 28 | 23 | Test di contratto AST e di contratto: migrazioni (FK con nome, NOT NULL con server_default, unique index preceduto da DELETE); risposte finte contro output_schema dei ruoli; classi Pydantic con nome unico e kwargs ⊆ campi; colonne *_id con ForeignKey; fileConfig con disable_existing_loggers=False; ogni annuncio con url http(s) assoluto; try attorno a httpx con httpx.HTTPError; DictReader, ZipFile, json, xml solo nei helper; import di ogni modulo in sottoprocesso; route con UploadFile con test; stati backend uguali al frontend; colonne coperte da merge; strumenti MCP di invio senza parametro confirm booleano | test di contratto AST | alto | 25, 313, 543, 188, 554 (25: l'AST vede l'assenza di DELETE, non la sua correttezza; 313 e 543: il silenzio su più pagine e un urljoin dentro try non si vedono con regole sintattiche) |
| Bash e Stop: pipe che nasconde l'esito, escape nei comandi, attese CI | 25 | 22 | Hook PreToolUse su Bash che blocca pipe a tail/head seguita da && o ;, heredoc o python -c con barre rovesciate, sed -i con indirizzi di riga o escape, grep su *.gen.ts/openapi.json senza cut/-o, gh pr checks --watch senza gh run list prima, --body-file pr.md; e hook Stop che segnala commit non pushati e file non tracciati | hook | basso | 372, 399, 626 (il hook obbliga a controllare l'elenco dei controlli, ma non garantisce che siano già registrati) |
| Python: testo, encoding e lint su test e script | 18 | 17 | Test di contratto AST su backend/tests e scripts/: open, read_text e write_text senza encoding/newline o binari; monkeypatch.setattr su moduli della stdlib o target stringa non risolvibile; caratteri non cp1252 nelle stringhe degli scripts; st_mtime senza _ns come chiave di cache; più ruff check --no-fix su ARG/F401 e il cricchetto di mypy | test di contratto AST + regola ruff | medio | 5 (il from-import che sostituisce un nome locale non si vede dalla stringa del target) |
| Frontend: tipi e pattern vietati nei sorgenti | 17 | 15 | check.sh: tsc --noEmit su src e tests (già esistente, deve includere i test) e vite build prima di tsc se cambiano le rotte; grep vietati: Intl e toLocaleString nei test, capitalize( sugli id, Number(e.target.value), z.object( nei file di rotta, onSettled a freccia con invalidateQueries, props chiamate role o aria-*, spread di classi, --unsafe negli script, describe/test esportati come nomi | controllo in check.sh | basso | 123, 321 (il grep trova Number(e.target.value) e la regex copre solo la forma a freccia di onSettled; la correzione è una scelta di componente) |
| Test: stato condiviso sul DB di prova, ordine e concorrenza | 19 | 11 | Controllo in check.sh (CI): la suite backend gira anche in ordine inverso (flag nel conftest, senza nuove dipendenze) e un lock sul file DB di prova fallisce se un altro pytest lo usa | controllo in check.sh | alto | 7, 37, 238, 239, 292, 567, 644, 534 (thread, conteggi globali, scritture senza commit e cache di sessione non dipendono dall'ordine: li rivela solo il timeout o la lettura) |
| Mobile: overflow orizzontale e aree tattili | 7 | 7 | E2E in check.sh a 390 px su ogni pagina: scrollWidth ≤ clientWidth, controlli interattivi con area ≥ 40 px sul touch, tabelle che scorrono nel loro riquadro | controllo in check.sh | medio | — |
| Fine riga e file generati (CRLF, lint che riscrive tutto) | 8 | 6 | check.sh: git ls-files --eol non deve trovare file di testo tracciati con fine riga w/crlf su i/lf; un file con numstat vuoto ma presente in git status blocca il commit | controllo in check.sh | basso | 78, 222 (ruff format riscrive il contenuto del file: il controllo vede solo le fine riga) |
| YAML e configurazione CI/strumenti | 8 | 6 | check.sh: yaml.safe_load su .github/workflows e catalog/*.yaml; ogni job che esegue pytest installa il browser di Playwright; opzioni Playwright (--trace, --retries, --workers) non ripetute negli script; biome.json con vcs.useIgnoreFile; nessun npx negli script; id Ollama del catalogo con tag | controllo in check.sh | basso | 282, 424 (-) |
| E2E: pattern Playwright vietati (check, uncheck, networkidle, isVisible) | 8 | 5 | check.sh: grep su frontend/tests che segnala .uncheck(, .check( su interruttori del server, networkidle, isVisible() per decidere un clic, getByText/getByLabel con stringa breve senza exact, page.mouse., setTimeout nei test | controllo in check.sh | basso | 306, 315, 319 (il grep trova il pattern ma non sa se l'uso è corretto (movimenti successivi del mouse, contenitore giusto, holdApi)) |
| Messaggi all'utente: nessuna eccezione grezza | 6 | 5 | test di contratto AST: in funzioni che rispondono all'utente o scrivono notifiche e report, {exc}, str(exc) o type(exc).__name__ fuori da una chiamata di log fanno fallire il test; ogni eccezione nota del progetto ha un testo italiano in error_text | test di contratto AST | medio | 649 (copre str(exc); il resto della voce (regola «nel dubbio», controllo sul documento) è giudizio) |
| E2E: selettori e testi orfani rispetto al frontend | 5 | 4 | Script in check.sh che estrae da frontend/tests testi e data-testid di getByText/getByTestId, valori di selectOption e route api mockate, e verifica che esistano in frontend/src o nel client generato da openapi | controllo in check.sh | medio | 56 (un data-testid che esiste ancora in un'altra pagina passa il controllo) |
| Test: valori casuali e fissi che dipendono dall'esecuzione | 6 | 4 | grep/AST in backend/tests: uuid4() o random senza seme, suffissi hex[:N] con N<12, segnaposto letterali come <TEL_1>; un valore casuale o fisso deve avere un caso fisso e un confronto con regex | test di contratto AST | basso | 183, 71 (nomi fissi che collidono tra test sono un problema di dati condivisi, non di casualità) |
| Date e fusi orari | 8 | 3 | grep/AST: nei test date.today(), datetime.now() al livello del modulo e .replace(month=/year=); nel frontend new Date(...) con toLocaleString e toLocaleString fuori da lib/dates.ts | test di contratto AST | basso | 35, 164, 367, 403, 416 (orari di persone, confronti e ordinamenti tra fusi richiedono di sapere il significato del dato; il grep copre solo il lato frontend di 164) |
| Processo: TDD, worktree, incarichi, agenti (checklist) | 45 | 0 | Voci nella checklist di esecutore-tappa e revisore-pr: test rosso prima del codice, env del worktree (uv sync, bun install, .env finto), file vietati dell'incarico confrontati col piano, test che leggono un file toccato, nessun file letto in background toccato, prove con dati finti | voce nella checklist esecutore-tappa / revisore-pr | basso | 1, 2, 12, 52, 79, 143, 189, 212, 216, 233, 255, 259, 331, 333, 390, 500, 535, 542, 566, 611, 615, 616, 622, 630, 638, 650, 657, 658, 659, 8, 26, 100, 175, 245, 250, 251, 252, 579, 587, 588, 589, 619, 623, 651 (processo e giudizio: la checklist ricorda la regola, non la rileva nel codice (660 è già coperto dall'hook agent_guard)) |
| Lezioni per area: backend | 101 | 0 | Voce nella checklist revisore-pr per backend: sessioni, soglie, query, ordine di scrittura e dati di fonti reali vanno verificati nel diff | voce nella checklist revisore-pr | basso | tutte (giudizio non automatizzabile: la checklist ricorda la regola, il numero resta scritto nel registro) |
| Lezioni per area: frontend | 49 | 0 | Voce nella checklist revisore-pr per frontend: stato, cache, input numerici, focus e valori salvati vanno verificati nel diff e nei test | voce nella checklist revisore-pr | basso | tutte (giudizio non automatizzabile: la checklist ricorda la regola, il numero resta scritto nel registro) |
| Lezioni per area: E2E | 41 | 0 | Voce nella checklist revisore-pr per E2E: dati che restano nel DB, test in serie o in parallelo, attese e focus vanno verificati nel diff | voce nella checklist revisore-pr | basso | tutte (giudizio non automatizzabile: la checklist ricorda la regola, il numero resta scritto nel registro) |
| Lezioni per area: progettazione | 21 | 0 | Voce nella checklist revisore-pr e nel critico di spec: ogni scelta, funzione o dato citato nello spec si verifica sul codice o sulla fonte ufficiale prima dell'ok | voce nella checklist revisore-pr | basso | tutte (giudizio non automatizzabile: la checklist ricorda la regola, il numero resta scritto nel registro) |
| Lezioni per area: script | 17 | 0 | Voce nella checklist revisore-pr per script: errori non nascosti, percorsi Windows e Git Bash, sovrascritture di rapporti e log dei server verificati nel diff | voce nella checklist revisore-pr | basso | tutte (giudizio non automatizzabile: la checklist ricorda la regola, il numero resta scritto nel registro) |
| Lezioni per area: CI | 3 | 0 | Voce nella checklist revisore-pr per CI: avvio dei server, log dei job e semantica delle variabili GitHub verificati nel diff | voce nella checklist revisore-pr | basso | tutte (giudizio non automatizzabile: la checklist ricorda la regola, il numero resta scritto nel registro) |

## Voci per categoria

- **Contratti: schema, modelli, migrazioni, fonti, parser di terzi**: 4, 25, 88, 174, 240, 267, 302, 313, 362, 368, 373, 384, 394, 395, 396, 401, 410, 543, 583, 585, 596, 605, 628, 643, 647, 53, 188, 554
- **Bash e Stop: pipe che nasconde l'esito, escape nei comandi, attese CI**: 11, 29, 30, 90, 124, 192, 228, 230, 256, 257, 291, 295, 330, 370, 372, 391, 399, 577, 601, 614, 617, 624, 646, 655, 626
- **Python: testo, encoding e lint su test e script**: 5, 13, 47, 176, 263, 389, 411, 470, 472, 480, 481, 536, 553, 597, 627, 640, 652, 618
- **Frontend: tipi e pattern vietati nei sorgenti**: 54, 87, 117, 123, 134, 205, 206, 207, 243, 244, 247, 321, 393, 412, 533, 568, 610
- **Test: stato condiviso sul DB di prova, ordine e concorrenza**: 6, 7, 28, 37, 42, 72, 91, 138, 140, 232, 238, 239, 265, 292, 567, 644, 645, 297, 534
- **Mobile: overflow orizzontale e aree tattili**: 158, 160, 162, 190, 225, 219, 272
- **Fine riga e file generati (CRLF, lint che riscrive tutto)**: 78, 85, 128, 161, 184, 289, 222, 294
- **YAML e configurazione CI/strumenti**: 86, 303, 314, 350, 423, 557, 282, 424
- **E2E: pattern Playwright vietati (check, uncheck, networkidle, isVisible)**: 50, 135, 199, 300, 306, 315, 319, 632
- **Messaggi all'utente: nessuna eccezione grezza**: 165, 375, 376, 386, 546, 649
- **E2E: selettori e testi orfani rispetto al frontend**: 56, 84, 191, 226, 227
- **Test: valori casuali e fissi che dipendono dall'esecuzione**: 183, 305, 422, 520, 531, 71
- **Date e fusi orari**: 31, 35, 80, 115, 164, 367, 403, 416
- **Processo: TDD, worktree, incarichi, agenti (checklist)**: 1, 2, 12, 52, 79, 143, 189, 212, 216, 233, 255, 259, 331, 333, 390, 500, 535, 542, 566, 611, 615, 616, 622, 630, 638, 650, 657, 658, 659, 660, 8, 26, 100, 175, 245, 250, 251, 252, 579, 587, 588, 589, 619, 623, 651
- **Lezioni per area: backend**: 10, 18, 19, 32, 36, 41, 48, 61, 92, 98, 99, 114, 116, 125, 141, 142, 144, 146, 148, 149, 152, 153, 166, 168, 169, 180, 181, 186, 231, 234, 258, 264, 266, 271, 279, 301, 308, 311, 361, 364, 365, 366, 369, 371, 374, 379, 377, 387, 388, 392, 397, 398, 402, 413, 414, 415, 430, 431, 432, 433, 451, 452, 453, 454, 455, 456, 457, 522, 532, 545, 548, 549, 550, 555, 556, 559, 560, 562, 563, 564, 565, 570, 571, 578, 584, 594, 595, 599, 604, 606, 607, 608, 609, 613, 620, 641, 385, 530, 558, 603, 642
- **Lezioni per area: frontend**: 39, 60, 62, 63, 139, 95, 104, 107, 113, 120, 122, 145, 155, 159, 167, 170, 171, 172, 173, 177, 178, 179, 182, 185, 187, 194, 197, 202, 204, 208, 211, 214, 215, 217, 218, 241, 242, 248, 261, 262, 274, 284, 317, 322, 404, 572, 574, 575, 269
- **Lezioni per area: E2E**: 38, 40, 46, 64, 106, 118, 137, 156, 157, 193, 198, 209, 210, 213, 220, 235, 254, 260, 268, 275, 278, 281, 283, 286, 304, 309, 316, 318, 378, 573, 581, 582, 591, 592, 593, 631, 653, 203, 236, 307, 420
- **Lezioni per area: progettazione**: 150, 200, 201, 270, 273, 287, 360, 421, 434, 482, 501, 538, 539, 540, 541, 569, 576, 602, 612, 637, 656
- **Lezioni per area: script**: 81, 89, 221, 223, 229, 246, 249, 253, 400, 471, 490, 491, 547, 629, 654, 224, 380
- **Lezioni per area: CI**: 298, 323, 351
