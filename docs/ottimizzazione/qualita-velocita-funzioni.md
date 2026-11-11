# Qualità, velocità e funzioni nuove — consumo e ottimizzazioni

Piano: `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni.md`.

## Consumo

| Blocco | Chiamate | Token dei subagenti | Tentativi ripetuti | Note |
|---|---|---|---|---|
| Analisi · ricerca online | 90 | 183k | 0 | un subagente; tre tabelle e una classifica |
| Analisi · backend (API, core, AI) | ~60 | 350k | 1 ripresa | interrotto dal limite d'uso e ripreso |
| Analisi · backend (annunci, documenti, CV) | ~70 | 404k | 1 ripresa | come sopra |
| Analisi · codice del frontend | ~60 | 312k | 1 ripresa | come sopra |
| Analisi · interfaccia dal vivo | 86 | 333k | 1 ripresa | 35 voci con schermate e misure; ha dovuto scrivere da sé l'avvio su Linux e i dati finti |
| Spec, piano, domande | ~25 | 0 | 0 | quattro domande di scelta e una di approvazione |
| T1 · sicurezza e privacy (17 voci) | ~75 | 0 | 3 | fatta senza subagenti; 7 commit, 40 test nuovi, 3 guardie verificate con una mutazione |
| T2 · bug del backend (19 voci) | ~110 | 0 | 6 | fatta senza subagenti; 7 commit; backend 1849 verdi, E2E 177 verdi al primo giro; 60 test nuovi (rossi prima della correzione); helper nuovi: `applications.accounts.pick_account`, `clock.day_start`/`local_date`, `providers.base.readable`, `tests/utils/locks.write_lock_free` |
| T3 · bug del frontend e accessibilità (17 voci) | ~100 | 0 | 8 | fatta senza subagenti; 6 commit; 6 file di test unitari nuovi (33 test, rossi prima), 1 E2E nuovo (4 test); E2E 177/181 al primo giro: 3 rossi veri (lettera, appunti, barra di stato) corretti e verificati con un giro mirato; helper nuovi: `lib/queryKeys`, `lib/drafts`, `lib/cancel`, `runDownload`, `romeDay`/`romeInputValue`/`romeInputToIso`, `onboardingState`, `chatSession` |
| T4 · velocità (P1–P12) | ~120 | 0 | 4 | fatta dal coordinatore senza subagenti; 4 commit; 12 test nuovi (rossi prima); script nuovi `scripts/misure.sh` + `scripts/design/misure.mjs` e `scripts/prepr.sh`; recharts sostituito da un grafico SVG; misure prima/dopo in `velocita-t4.md` |
| T5 · grafica dal vivo (G, resto di F1) | ~110 | 0 | 5 | fatta dal coordinatore; 13 commit; fatte G1–G5, G7, G9, G11–G14, G16, G17, G20, G22, G24, G29, G35 e regole di rifinitura; tutte le chiavi radice in `K`; 7 E2E e 8 test unitari nuovi (rossi prima); script nuovo `scripts/design/scatti.mjs` (schermate e scorrimenti orizzontali) |
| T6 · ricerca veloce e comandi | ~95 | 0 | 5 | fatta dal coordinatore; FTS5 per tipo con trigger e ricostruzione all'avvio, API con test di separazione e conteggio delle query, palette Ctrl+K, scorciatoie, interruttore; tavola nel mockup; 7 test backend, 5 unitari, 3 E2E nuovi |
| T7 · affinità in locale | ~70 | 0 | 2 | fatta dal coordinatore dopo la scelta dell'utente sulle dipendenze; prova del modello in un ambiente a parte; solo model2vec (niente sqlite-vec); 9 test backend e 2 E2E nuovi |
| T8 · annuncio fantasma e fonti nuove | ~75 | 0 | 3 | fatta dal coordinatore; 4 segnali con pesi e spiegazione (migrazione 0088); 3 adattatori con fixture da risposte vere; trovato e corretto un bug latente dell'elenco annunci (oggetti scaduti dopo il commit); 14 test backend e 1 E2E nuovi |

## Sprechi trovati e ottimizzazioni applicate

- **Cinque subagenti insieme** hanno esaurito il limite d'uso: quattro si sono fermati e sono stati ripresi. Regola 233:
  al massimo tre in parallelo. Le tappe di correzione si fanno senza subagenti: ogni voce ha già file e riga nel rapporto.
- **Un `grep` su un file generato** ha portato 20 KB nel contesto (regola 228, aggiunta anche alla skill).
- **`scripts/mig.sh`** falliva in silenzio senza `.env`: ora imposta da solo i valori di prova (regola 229).
- **Test scritti a gruppi:** i test di più voci vicine si scrivono in un solo comando e si lanciano una volta per vedere
  il rosso; poi una sola modifica con uno script Python ad ancore di testo (niente Edit uno per uno, niente riletture).
- **Helper unici al posto di correzioni sparse:** `jobs.clean` (testo esterno), `core.throttle` (tentativi),
  `webpolicy.guard_requests` (browser), `profiles.delete.owner_cleanup` (file e segreti). La skill li elenca nella
  checklist nuova «sicurezza delle rotte», così la prossima funzione li riusa senza cercarli.
- **T3: sostituzioni in blocco con script ad ancore** (chiavi di cache in 28 file, `disabled` in 26) invece di Edit uno per
  uno; ma uno scanner di tag JSX che si fermava al primo `>` (quello di `=>`) ha inserito doppioni: due tentativi in più
  (regola 244). Asserzioni su sorgenti intere con `includes()` e `toBe(true)`, non `toContain` (regola 241).
- **T3: `scripts/commit.sh` fa sempre il push**: ora `NO_PUSH=1 scripts/commit.sh …` committa soltanto (regola 245).

- **Da T4: lavoro diretto senza subagenti** (scelta dell'utente). T3 con un subagente: 246k token e 142 chiamate per 17
  voci; da T4 niente briefing ripetuti né riletture di CLAUDE.md, piano e rapporto a ogni tappa.
- **T4: misurare il «prima» con lo stesso script** prima di fidarsi del «dopo»: due misure sbagliate (CORS su `:4173`,
  navigazione finta con `popstate`) sono state scoperte così (regole 246, 249). `scripts/misure.sh` ora è riusabile.
- **Push falliti in silenzio dopo lo squash** (7 commit solo in locale, PR #119 unita vuota): `commit.sh` unisce da solo
  la storia remota con `merge -s ours` e segnala il push non riuscito (regole 250, 252). Il force push è bloccato.
- **Esiti di comandi nascosti** (`; ` al posto di `&&`, pipe senza `pipefail`): un errore di lint è entrato in `main` con
  T5 (regole 256, 257). Ora `set -o pipefail;` e `echo lint=$?` quando l'output si scarta.
- **Mai toccare l'albero mentre gira l'E2E** (regola 251): il tempo di attesa si usa per leggere la tappa dopo, scaricare
  fixture o fare prove in un ambiente a parte (T7: model2vec provato nello scratchpad prima di aggiungerlo).
- **Regressioni trovate dal giro E2E completo, non dai test mirati** (rubrica a pagine, «Cerca» ambiguo, elenco annunci
  senza `id`): il giro completo a fine tappa resta obbligatorio (regole 261, 262, 264).
- **Dipendenze:** l'affinità usa solo `model2vec` (eccezione approvata); `sqlite-vec` e `@tanstack/react-virtual`
  evitati con numpy e `content-visibility`; tolte 6 dipendenze inutilizzate del frontend e recharts.
