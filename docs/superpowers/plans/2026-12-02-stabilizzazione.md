# Stabilizzazione e contratti — piano

**Stato:** approvato dall'utente il 02/12/2026 (sera); eseguito il 03/12/2026, S1–S6 chiuse (registro in fondo). Restano le prove a mano dell'utente (`docs/prove/stabilizzazione.md`), passo successivo nella roadmap.
**Fonte:** `docs/ottimizzazione/inventario-2026-12-02.md` (misure, prove con file:riga, gravità).
**Decisione dell'utente (02/12/2026):** prima tutti i problemi e gli errori risolti e SearchJob stabile, poi si
riprendono le tappe T6–T17 del piano «Otto funzioni». Ogni lavoro lascia contratti espliciti, così le funzioni e i
collegamenti nuovi si aggiungono senza toccare gli interni.

Non c'è uno spec a parte perché il piano non aggiunge comportamenti all'app. L'unica eccezione è l'avviso di build
fallita (S2), descritto qui.

## Obiettivo: cosa vuol dire «stabile»
- `quick.sh`, `prepr.sh` e `check.sh` verdi su Windows senza eccezioni a memoria: mypy alla base, lint a 0,
  `tsc` a 0 anche nei test.
- Avvio su Windows: nessun errore nascosto (build, backup, ambiente Python). Se qualcosa fallisce, l'utente lo vede.
- Test deterministici: nessuno dipende dal tempo reale o dall'ordine dei thread, e gli E2E passano 3 volte di fila.
- Contratti verificati da test: fonti, provider AI, client dell'interfaccia, confini tra moduli.
- Documenti veri: piani, roadmap e architettura descrivono lo stato reale.

## Tappe (una PR ciascuna, in ordine)

| Tappa | Contenuto | Voci dell'inventario | Sforzo |
|---|---|---|---|
| S1 | **Strumenti affidabili.** I 3 errori mypy che compaiono solo su Windows (`claude_cli.py:108` killpg, `keyguard.py:25-26` windll) si correggono con controlli `sys.platform` che mypy capisce, non spegnendo Windows. Override mypy per il codice adattato `documents/mrz/*` (375 errori), con la base riscritta. `mypy.sh` accetta anche i percorsi con `\`. `.gitattributes` con `* text=auto eol=lf` e rinormalizzazione (un commit solo per i fine riga). `bun run lint` diventa di sola verifica (`lint:fix` per scrivere). Tipi `bun:test` per `frontend/tests` (95 errori di tsc). `python3` → interprete trovato da sé in `mutate.sh` e nella skill; `/opt/pw-browsers` solo come ripiego in `e2e.sh` e `misure.sh` | 1, 2, 3, 11, 13 | S–M |
| S2 | **Avvio senza errori nascosti.** `avvia.ps1`: crash di `setup_env.py` (riga 46), backup non controllato (184-187) e `Py env` (101) diventano errori espliciti. Una build fallita scrive un segnale in `data/` e l'app mostra un avviso «interfaccia non aggiornata, vedi `data/logs/avvio.log`» (rimedio all'errore 290). Test Pester o Python sugli esiti dello script dove possibile | 4, 5 | M |
| S3 | **Test stabili e veloci.** Test della catena delle 95 migrazioni (upgrade → check → downgrade base → upgrade). Causa misurata dei 98 s di `test_summary_email_only_when_enabled`, poi la correzione. `test_form_deadline.py:32` e `test_search.py:149` senza tempo reale. I 6 `if (await x.isVisible())` degli E2E con attesa esplicita (errore 199). Infine `check.sh` 3 volte: ogni E2E che fallisce anche una sola volta si corregge alla causa | 6, 7, 8, 9 | M |
| S4 | **Contratti.** Test di contratto unico su ogni fonte registrata (`SourceAdapter`: `kind` unico, `fetch` con client finto e fixture → `RawJob` validi, errore di rete gestito) e su ogni provider AI (`Provider` con trasporto finto). Controllo che il client TypeScript generato sia allineato all'OpenAPI del backend (in `prepr.sh`). Interfacce pubbliche dichiarate per `profiles.sheet`, `profiles.preferences`, `cv.fidelity` e `privacy.sanitize`. Test dei confini (cricchetto: 216 import interni, il numero non può crescere). Sezione «Contratti e punti di estensione» in `architettura.md`: come si aggiungono una fonte, un provider, un connettore, un ruolo | 14 + richiesta dell'utente | M |
| S5 | **Pulizia.** Codice morto (`manual_items`, `read_mrz_image`). Dipendenze inutili (`@radix-ui/react-radio-group`, `@radix-ui/react-scroll-area`, `ty`). Radix da una sola fonte. `utils.py:57` non scrive più la risposta SMTP nel log (privacy). `obblighi.tsx`, `preferenze.tsx` e `settingsFields.ts` divisi per sezione. Chunk `NotesPanel` (543 kB, caricato a richiesta) diviso, se costa poco | 12, 15, §3 | M |
| S6 | **Documenti e prova reale.** Stato e caselle dei piani delle fasi 1–8 e del rifacimento grafico. Roadmap senza i due debiti falsi (mypy dovuto alla piattaforma, JS iniziale già chiuso il 12/11). Prova reale: avvio da `Avvia SearchJob.bat`, ricerca vera sulle fonti attive, numero della misura di anonimizzazione già presente (`test_pseudonymize.py:40`, almeno il 98% trovato) riportato nella retrospettiva. `check.sh` completo, retrospettiva in `docs/ottimizzazione/stabilizzazione.md` | 10 + debiti noti | S–M |

Stima totale: 6–9 ore di lavoro, più il tempo dell'utente per la prova reale.

## Scelte fatte (cambiabili dall'utente)
- **mypy:** si corregge il codice per Windows invece di controllare come se fosse Linux. L'app gira su Windows,
  quindi quei rami vanno controllati.
- **Fini riga:** LF per tutto il repo. È la causa provata dei 425 errori di biome e dei file «modificati» dopo ogni
  build.
- **Avviso di build fallita:** è l'unico cambiamento visibile. Lo considero una correzione, perché oggi l'errore resta
  nascosto (errore 290).
- **Confini tra moduli:** niente riscrittura generale, che sarebbe lunga e rischiosa. Interfacce dichiarate e
  cricchetto, poi si riduce il numero zona per zona durante T6–T17.

## Dopo la stabilizzazione
Si riprende il piano `2026-11-12-otto-funzioni.md` da T6. Ogni tappa usa i contratti di S4: una fonte nuova
(T9–T11, T17) passa il test di contratto delle fonti; il server MCP (T12) e i connettori li aggiungono alla
sezione dei contratti.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| S1 | vedi titolo «S1 strumenti» | mypy 273 su Windows e Linux (era 644/270); biome 0 senza `--write` (`lint` verifica, `lint:fix` scrive); `tsc -p .` 0 errori anche in `tests/` (era 95) con `tests/bun-test.d.ts` al posto di `@types/bun`; i 358 test unitari del frontend non giravano in nessuno script: ora in `quick.sh` e `check.sh`, in ordine casuale, verdi 7 volte su 7 dopo il preload del DOM (errore 293); un pulsante solo icona di 32 px sul telefono corretto (`SavedSearchTabs`); `mutate.sh`, `e2e.sh`, `misure.sh` funzionano su Windows; `scripts/fine-riga.py` porta in LF le copie di lavoro esistenti |
| S2 | vedi titolo «S2 avvio» | `frontend-stale` esce con 10 se l'interfaccia è aggiornata: un crash di `setup_env.py` (1) ora ricompila invece di saltare; `Py env` e `Py backup` controllati in `avvia.ps1` (senza backup il database non si aggiorna, così «i tuoi dati sono al sicuro» è vero); build fallita → `frontend-failed` lascia `data/.interfaccia-non-aggiornata` e l'app mostra un avviso sotto l'intestazione (`GET /utils/startup-status/`, `core/startup.py`), che sparisce alla build riuscita; nome del segnale uguale fra script e backend con un test di contratto; test che `avvia.ps1` controlli ogni esito; 9 test nuovi del backend, 3 del frontend |
| S3 | fatta (03/12/2026) | E2E isolati (`scripts/e2e.sh`, porte 8010/5180, dati in una cartella temporanea), test delle migrazioni, database dei test per processo, test senza tempo reale; due bug veri corretti (SFL con PUT concorrenti, appunti con due letture insieme su un profilo nuovo); errori 296-309. Numeri finali: `check.sh` senza E2E con backend 1974 passati in 187 s (prima 387 s), mypy 273 = base, frontend 361 unitari; E2E 3 giri di fila da 220 passati, 0 falliti, 2,0 min ciascuno (4 worker, senza ripetizioni). Il workflow per GitHub Actions è pronto in `scripts/ci/check.yml` ma non attivo: serve `gh auth refresh -h github.com -s workflow` e poi copiarlo in `.github/workflows/` |
| S4 | fatta (03/12/2026) | Contratto delle fonti (`test_source_contract.py`: 13 fonti con caso, 18 letture di prova, `email_alert` esente perché IMAP) e dei provider (`test_provider_contract.py`: Anthropic e OpenAI compatibile, `claude_cli` esente perché sottoprocesso); tre difetti veri corretti (`jobspy` mancava da `SourceKind`, `jsonld` e `agency` con la rete giù restavano «attiva» con 0 annunci); `prepr.sh` verifica il client TypeScript (`client.sh --verifica`, corretto il controllo che non vedeva nulla); interfacce pubbliche di `profiles`, `cv`, `privacy`; cricchetto dei confini 239 → 163 (`backend/confini-base.txt`); mypy 273 → 272; `SKIP_E2E=1 check.sh` 2038 test del backend, 361 unitari del frontend, build ok; errori 310–313 |
| S5 | parte B (03/12/2026), titolo «S5 parte B» | Tolti `manual_items`, `read_mrz_image` e `ocr_image` (usata solo da lì); tolti `ty` e i pacchetti `@radix-ui/react-*` (12, di cui 2 mai importati): i 15 componenti `ui/` importano da `radix-ui`, che contiene le stesse versioni (lock controllato), così la libreria ha una sola fonte; `utils.py` scrive nel log solo il codice SMTP, non la risposta con il destinatario (`test_email_log.py`, rosso prima); divisi per sezione `settingsFields.ts` (694 → 56 righe più `Settings/fields/`, un file per sezione), `obblighi.tsx` (515 → 87, 5 componenti in `Obligations/`) e `preferenze.tsx` (448 → 125, 5 file in `Preferences/`) senza cambiare comportamento; la fixture `db` dei test dipende da `test_db_file` (errore 332: un file di test da solo finiva con un errore di chiusura). `NotesPanel` lasciato: dentro non c'è un evidenziatore con tutti i linguaggi (l'ipotesi dell'inventario non regge, `highlight.ts` è un'estensione nostra di poche righe) ma tiptap, ProseMirror e `tiptap-markdown`, che servono tutti insieme all'apertura degli appunti: dividerli in più file toglie solo l'avviso di Vite senza caricare meno, e alleggerirlo davvero vuol dire cambiare l'editor. i 3 test unitari che leggevano il testo delle pagine ora leggono la sezione giusta (errore 333); mypy 272 → 271; errori 330–333 |
| S6 | chiusa (03/12/2026): PR #24 «S6: documenti e prova reale», poi #25 (E2E sull'interfaccia compilata), #28 (ripristino robusto ai file bloccati), #31 e #34 (stabilità); le prove a mano dell'utente passano alla fase 6 del processo (roadmap) | Riga «Stato: eseguito» con l'ultimo commit e la retrospettiva sui piani delle fasi 1–6, 8 e del rifacimento grafico (caselle non spuntate a posteriori); debiti falsi della roadmap già tolti in S5; guida d'uso (`avvio.md`: verifica in CI, E2E isolati, avvisi di avvio), `architettura.md` (strumenti) e README allineati; anonimizzazione 42/42 (100 %) sui 10 casi finti, soglia 98 %; rossi isolati su Windows cercati nei log della CI: `ERR_CONNECTION_REFUSED` (`admin.spec.ts:168`, `sign-up.spec.ts:112`) e pagina vuota dopo `goto` 3 volte su 79 giri (`board.spec.ts:90`, `dashboard.spec.ts:213`, `grafica-rimandate.spec.ts:73`), una sola famiglia: il browser non riceve i file dal Vite di sviluppo (schermata `#121212` senza il CSS dell'app; l'ottimizzatore di Vite escluso). Causa provata dalla prima traccia vera (run 47095353350): `ERR_CONNECTION_REFUSED` su un singolo modulo del Vite di sviluppo, meccanismo non provato, nessuna correzione in S6: la traccia ha provato la causa (errore 420), rimedio possibile E2E sull'interfaccia compilata; osservati anche `notes.spec.ts:191` e `user-settings.spec.ts:87` (PR #17, non analizzati); `test_outreach_respects_send_window` reso deterministico con id fissi (errore 422); `settings.spec.ts:138` osservato (attesa di 5 s con pagina caricata); la traccia non era mai registrata per `--trace off` in `e2e.sh` (errore 423); accesa appesantiva Windows, ora spenta e da accendere a mano (errore 424); pytest pesa il 76–78 % di `check.sh` su Windows (263 s su 339–347), proposta di `pytest-xdist` con i numeri in `ottimizzazione/stabilizzazione.md`, non aggiunta; `check.sh` completo = gli 8 controlli della CI sulla PR; prove a mano (avvio da `Avvia SearchJob.bat`, ricerca vera, bacheca da tastiera) in `docs/prove/stabilizzazione.md`; errori 420–421 |

## Stabilità 2 (05/12/2026)

**Stato:** chiusa il 05/12/2026 (SB1 #83, SB3 #84, SB2 #87; errori riuniti in `errori.md`). Ok dell'utente il 05/12/2026. Fonte: `docs/idee/quaderno.md`, «Lavori aperti per la
stabilità». Cinque lavori, ognuno dalla causa vera (debug sistematico) con un test rosso prima della correzione.
Regia nella sessione principale, una tappa per subagent `esecutore-tappa` in un worktree, poi `revisore-pr` sul diff
(un difetto HIGH blocca). Errori nuovi in `docs/ottimizzazione/errori-stabilita2-<tappa>.md`.

| Tappa | Lavori | Contenuto | File (disgiunti) | Ordine |
|---|---|---|---|---|
| SB1 | 3, 4 | **Controlli AST più severi.** `test_20` pretende un `timeout=` esplicito e non `None`; i controlli sulle chiamate (regole 20 e 69) riconoscono i nomi importati con `from x import y` (e `import x as z`), con test di contratto sul controllo stesso che coprono entrambe le forme. Si correggono le chiamate trovate | `backend/tests/test_error_rules_code.py` (regole 20 e 69) e le chiamate di rete o di file trovate, esclusi i file di SB3 | in parallelo con SB3 |
| SB2 | 1 | **Le GET non scrivono.** `list_jobs` (etichette di freschezza) e `list_sources` (fonti predefinite al primo elenco): la scrittura va dove serve (avvio, job o POST), si toglie `EXEMPT` dal contratto delle regole 68 e 110. Una scelta di prodotto si chiede a Carlo, non si decide | `api/routes/jobs.py`, `api/routes/sources.py`, il punto dove va la scrittura, `test_error_rules_code.py` (solo `EXEMPT`) | dopo SB1 (stesso file di test) |
| SB3 | 2, 5 | **Date col fuso e cache del catalogo.** DTZ011 riaccesa in `backend/pyproject.toml`, `date.today()` sostituita dai giorni di Europe/Rome (regola 57). `catalog/files.py`: la chiave della cache diventa `st_mtime_ns` più la dimensione, oppure la cache si invalida in `save_yaml`; prova con ripetizioni del solo `tests/catalog/test_user_sites.py` (errori 597 e 652) | `backend/pyproject.toml`, gli 8 file con `date.today()`, `catalog/files.py`, i loro test | in parallelo con SB1 |

Chiusura del blocco: `py -3 -I scripts/riunisci_errori.py` (riunisce anche `errori-P4bis.md` ed
`errori-openaction.md` se già in `main`), registro qui sotto, roadmap e quaderno.

### Registro di Stabilità 2
| Tappa | PR | Esito |
|---|---|---|
| SB1 | #83 | Fatta: i controlli delle regole 20 e 69 risolvono gli import (`import x as z`, `from x import y`) e `timeout=None` conta come assente. 6 test di contratto con falsi positivi, 6 mutazioni rilevate; nessuna chiamata dell'app da correggere (23 di rete, 48 di file, 6 sottoprocessi già a posto). |
| SB2 | #87 | Fatta: `list_jobs` ricalcola le etichette su copie (salvate a fine ricerca e ogni ora da `jobs/freshness.py`), fonti predefinite create al POST del profilo e all'avvio, `EXEMPT` tolto. Resta `get_settings`, che scrive alla prima lettura (quaderno). |
| SB3 | #84 | Fatta: DTZ011 accesa, 8 `date.today()` diventano `clock.today_rome()` con test a ora fissa (più SFL, qualità del CV, avvisi email e il controllo `test_rome_today_rule.py`). Cache del catalogo: causa il solo `st_mtime` (scatti di ~15 ms su Windows), chiave `(st_mtime_ns, st_size)` più invalidazione in `save_yaml`; `test_user_sites` 30/30. |
