# Ridisegno variante F nell'app vera — piano di implementazione

> **Per gli agenti:** una tappa = un subagent nuovo (`esecutore-tappa`) in un worktree da `main` aggiornato, una PR.
> Il piano fissa obiettivo, file, test e dipendenze; i corpi li scrive chi esegue, con TDD.

**Goal:** portare nell'app grafica, pagine, finestre e funzioni del prototipo variante F.

Spec: [`../specs/2026-12-05-ridisegno-variante-f.md`](../specs/2026-12-05-ridisegno-variante-f.md), approvato dal
capo il 06/12/2026 (decisioni in §5.0, funzioni F1–F65 in §4). Regole cambiate nello spec principale: §17 di
[`../specs/2026-11-08-searchjob-design.md`](../specs/2026-11-08-searchjob-design.md). Fonte della grafica:
artefatto https://claude.ai/artifact/VFBbFEvLRQHKoyS6Z7nXcm e `docs/design/prototipo/`.

**Stato:** piano scritto il 06/12/2026, nessuna tappa partita.

## Regole aggiunte dal capo (06/12/2026)
Valgono per ogni tappa R1-R10.
1. **Confronto con il prototipo:** prima di unire, screenshot delle pagine toccate contro le stesse pagine del
   prototipo (`docs/design/prototipo/`, `build.py`, rotta con hash) a 1366×768, tema scuro, affiancati in
   `docs/prove/ridisegno/R<n>/`. Una differenza non giustificata blocca l'unione; le altre si correggono o si scrivono
   nella descrizione della PR con il motivo.
2. **Critico indipendente:** prima di unire, un subagente nuovo che vede solo il prototipo e il risultato verifica se
   è il meglio ottenibile (usabilità, accessibilità, leggibilità a 1366×768, velocità, coerenza). Lo lancia la regia.
3. **Migliorie rispetto al prototipo:** si possono fare; ogni cambiamento va in `docs/design/migliorie/R<n>.md`
   (pagina o funzione, com'era nel prototipo, cosa cambia, perché, prova con screenshot o misura), compresi i
   suggerimenti del critico non applicati, con il motivo.
4. **R10** riunisce i file in `docs/design/migliorie.md`, ordinato per pagina, per il capo.

## Global Constraints
- Percorsi del frontend relativi a `frontend/src/`, del backend a `backend/searchjob/`.
- TDD: prima il test (unitario, contratto API, E2E), poi il codice. Ogni pagina toccata si prova anche con
  **profilo, preferenze e documenti vuoti**. In locale solo il file di test che si scrive e il lint dei file toccati;
  suite, `mypy.sh`, E2E e client li verifica la CI (8 controlli su 8 prima di unire).
- **E2E sui flussi cambiati:** ogni tappa aggiorna o scrive gli E2E dei flussi che sposta (`frontend/tests/*.spec.ts`)
  e lancia `scripts/e2e-schemi.sh`; un testo o una rotta cambiati si cercano in tutti gli E2E prima della PR.
- **Prove prima/dopo:** `docs/prove/ridisegno/R<n>.md` con le schermate a 1366×768 delle pagine toccate prima e dopo
  (`scripts/design/screenshot.mjs`, PNG in `docs/prove/ridisegno/R<n>/`), i numeri di `scripts/misure.sh` (JS
  iniziale e richieste) e il confronto con la rotta del prototipo. Il JS iniziale non cresce più di 5 % senza motivo
  scritto.
- **Revisione indipendente** del diff con `revisore-pr` su ogni tappa; R9 ha in più una revisione di sicurezza dedicata
  (§R9).
- Nessuna dipendenza nuova; Inter e Geist Mono si copiano da `docs/design/prototipo/fonts/` con le licenze OFL.
- Solo PC (1366×768, riduzione fino al 200 %), solo tema scuro. Privacy invariata: nessun flusso nuovo verso
  l'esterno fuori da quelli dello spec.
- Colori solo da `styles/tokens.css`: da R1 `scripts/design/colori.mjs --conta` non cresce; ogni tappa toglie i colori
  scritti dai file che tocca.
- Rotte del backend nuove: `scripts/client.sh` e file generati nella stessa PR; in conflitto si rigenerano, mai a mano.
- Migrazioni: una per tappa al massimo, con `scripts/mig.sh`; la seconda PR di un'ondata parallela rinumera dopo il
  rebase.
- **Errori:** `docs/ottimizzazione/errori-ridisegno.md`, ognuno sotto l'intestazione della sua tappa (già presenti):
  così le PR in parallelo toccano parti diverse del file. Stesse colonne di `errori.md`, numero libero; R10 li riunisce
  con `scripts/riunisci_errori.py`.
- Roadmap, architettura e registro: righe nella descrizione della PR; le porta nei file R10 (e la tappa sequenziale
  che li cambia da sola, R1–R4).
- Lo spec principale lo riscrive solo R10, che porta nel testo delle sezioni le righe del §17.
- **Regola di Carlo per R8b, R9b e R10 (06/12/2026):** il critico parte **prima** dell'esecutore e scrive dal prototipo la
  lista di ciò che deve esserci in `docs/design/migliorie/<tappa>-lista.md`; l'esecutore parte da quella lista e alla
  fine il critico la ricontrolla. Se un'altra tappa ha toccato la stessa sezione, si unisce `main` e si tengono
  entrambe le versioni.
- **Voto prima dell'unione (regola del capo, 06/12/2026):** nessuna tappa si unisce con 10 controlli verdi e basta. Un
  critico dà un voto da 1 a 10 su tre assi: grafica rispetto al prototipo, profondità delle funzioni, comodità d'uso.
  Serve almeno 9 su ogni asse; sotto il 9 si riparte a correggere. L'unione la decide la regia, mai l'esecutore.
- **R10:** il confronto con il prototipo si misura con `pixelmatch` (percentuale di pixel diversi per pagina, sulle
  schermate a 1366×768), non a occhio; i numeri vanno in `docs/prove/ridisegno/R10.md`.
- Non toccare `.github/workflows`, `scripts/unisci-tappa.sh`, `scripts/pr-stato.sh`, `.claude/agents`.

## Ordine e parallelismo

| Ondata | Tappe | Dipende da |
|---|---|---|
| 1 | R1 → R2 → R3 → R4 (in sequenza) | — |
| 2 | R5 ∥ R6 ∥ R7 | R4 unita |
| 3 | R8 ∥ R9 ∥ R7b | R4 unita (nuovo ordine di Carlo, 06/12/2026: **non** aspettano l'unione di R5 e R6, perché i loro file sono disgiunti) |
| 4 | R8b ∥ R9b | R8 e R9 unite |
| 5 | palette | R8b e R9b unite |
| 6 | R10 | R8, R9, R7b, R8b, R9b e la palette unite; per il Collaudo anche la finestra della sessione finestra-collaudo su `main` |

**Nuovo ordine (decisione di Carlo, 06/12/2026):** R8, R9 e R7b partono senza aspettare l'unione di R5 e R6 (file
disgiunti, tabella qui sotto); **R7b si fa prima di R10**; al massimo **4 esecutori attivi** alla volta; il revisore e il
critico di una tappa partono **in parallelo**, non uno dopo l'altro. Il motivo: chiudere prima senza perdere qualità.

**Ordine finale (decisione di Carlo, 06/12/2026):** R7b ∥ R8b, poi la PR palette, poi R10. R8b parte nel primo posto libero dopo l'unione di R8.

### File condivisi: a chi vanno (dallo spec R0 §6.1)
Ogni file condiviso ha **un solo proprietario**; le altre tappe lo usano senza modificarlo.

| File | Proprietario | Le altre tappe |
|---|---|---|
| `routes/_layout/annunci.tsx`, `components/Jobs/JobsView.tsx` | R4 | R4 aggiunge i due punti d'aggancio: apre `components/Jobs/NewSearch/NewSearchDialog.tsx` (R4 lo crea come involucro dell'attuale `JobsSearchBar`) e `components/Jobs/AddJobDialog.tsx` (invariato). R5 e R8 lavorano solo dentro quei componenti |
| `lib/jobFilters.ts`, `hooks/useSavedSearches.ts` | R5 | R4 non li modifica |
| `components/Jobs/NewSearch/*` | R5 (dopo la creazione in R4) | — |
| `components/Jobs/AddJobDialog.tsx`, `routes/importa.tsx` | R8 | — |
| `components/Jobs/JobDetail.tsx`, `components/Dashboard/TopJobs.tsx` | R4 | R8 non li modifica: cambia solo `Applications/useQuickApply.tsx` e `SendPreviewDialog.tsx` |
| `components/Profile/CvAtsCheck.tsx` | R6 | R7 e R8 lo usano |
| `components/Profile/CvQuality.tsx` | R7 | R8 (`Applications/CvReport.tsx`) lo usa |
| `components/Settings/SaveFromSite.tsx` | R9 | R8 linka la sezione |
| `components/Settings/ApplicationsSection.tsx` | R8 | R9 non lo modifica |
| `components/Settings/useAppSettings.ts`, `settingsFields.ts` | R9 | R8 li usa in lettura |
| Selettore della soglia, quadrante, livelli | R3 (`components/Vote/*`, `components/Levels/*`) | R4, R7, R9 li usano |
| Backend: `settings/models.py`, `api/routes/app_settings.py` e la migrazione dei campi nuovi (soglia come voto, «Da solo» e limiti, spontanee 5, esperimenti spenti, livelli dei criteri) | R3 | R4, R8, R9 li leggono |
| Backend: `jobs/score.py` (voto, limite d'età) | R4 | R9 non lo modifica |
| Backend: `jobs/rules.py` (criteri a 4 livelli) | R9 | — |
| Backend: `profiles/preferences.py` | R7 | R9 legge `work_modes` e il livello |
| `docs/superpowers/specs/2026-11-08-searchjob-design.md` | R10 | — |
| `client/*.gen.ts`, `routeTree.gen.ts` | generati | si rigenerano dopo ogni rebase |

Con questa assegnazione R5/R6/R7 e R8/R9 non hanno file scritti da due tappe.

## R1 — Token, caratteri, lint, Collaudo
- **Obiettivo:** il sistema grafico dello spec §2 nel repo, senza cambiare ancora l'aspetto delle pagine oltre ai
  valori dei token.
- **File:** nuovi `styles/tokens.css`, `styles/tints.ts`, `assets/fonts/` (Inter, Geist Mono, due OFL); `index.css`
  (alias shadcn); `frontend/package.json` (tolti i due `@fontsource`); `scripts/design/contrasti.mjs` (OKLCH),
  nuovo `scripts/design/colori.mjs`, `scripts/check.sh` (chiama `colori.mjs --conta`); `components/Collaudo/tema.css`
  se è su `main` (spec §2.6), altrimenti nota nell'incarico della sessione finestra-collaudo; `docs/design/guida-stile.md`.
- **Test:** `contrasti.mjs` sulle coppie della tabella §2.2 (testo ≥ 4,5:1, `--tx3` ≥ 7:1, bordi dei campi ≥ 3:1);
  test di `colori.mjs` (esadecimale, `rgb(`, classe di tavolozza, `--acc` fuori dall'elenco: rosso; `colori-ok:`:
  verde); test delle tinte; nessun nome definito due volte tra `tokens.css` e `tema.css`. E2E: tutti verdi senza
  cambi (è un cambio di valori).
- **Prove:** schermate di Pannello, Annunci, Profilo, Impostazioni prima/dopo; peso dei caratteri nel bundle.
- **Dipende da:** —.

## R2 — Guscio
- **Obiettivo:** barra laterale a gruppi, testata con data e ora, barra di stato, centro «Avvisi», «Le mie azioni»,
  Ctrl K ampliato, «Vai al contenuto», focus e annuncio al cambio pagina, dissolvenza di 160 ms.
- **File:** `routes/__root.tsx`, `routes/_layout.tsx`, `components/Sidebar/*`, `Common/StatusBar.tsx`,
  `Common/GlobalProgress.tsx`, `Notifications/Bell.tsx` (sostituito), `Tasks/ActivityButton.tsx`,
  `AgentErrors/ErrorsButton.tsx`, `Palette/*`, `lib/pageTransition.ts`, nuovi `components/Notices/*`,
  `components/MyActions/*`. Backend (precisa lo spec §4, che metteva F17 e F49 in R4): F17 «Le mie azioni» (modulo
  nuovo `useractions/`, rotte, migrazione), F48 Ctrl K (`quicksearch/`), F49 centro «Avvisi» (`dashboard/service.py`).
- **Test:** contratto di `useractions` (registra, annulla, profilo vuoto, azione già annullata); aggregatore degli
  avvisi con ogni sorgente vuota; FTS con sinonimi e date in parole. E2E: navigazione da tastiera, «Vai al contenuto»,
  Avvisi, Annulla dalla barra di stato, Ctrl K.
- **Dipende da:** R1.

## R3 — Componenti base e contratti delle impostazioni
- **Obiettivo:** i componenti che tutte le pagine usano, in `/componenti`; i campi nuovi delle impostazioni.
- **File:** `components/ui/*` (pulsanti, campi, tabelle, finestre, toast in basso al centro), nuovi
  `components/Box/*` (riquadro con tinta), `components/Vote/{Quadrant,VoteThresholdPicker}.tsx`,
  `components/Levels/LevelPicker.tsx`, `components/Common/{SaveStatus,SaveIndicator,Phases,EmptyState,PageHeader}.tsx`,
  `routes/_layout/componenti.tsx`. Backend: `settings/models.py`, `api/routes/app_settings.py`, una migrazione
  (soglia come voto di serie 7 con conversione dei valori salvati, interruttore «Da solo» spento con 3 al giorno e
  voto minimo, spontanee 5, esperimenti spenti, livelli dei criteri e dell'affidabilità con i valori del prototipo).
- **Test:** voto = `floor(score/10 + 0.5)` tra 1 e 10 (65 → 7, 64 → 6, 0 → 1, 100 → 10) uguale in Python e
  TypeScript; migrazione della soglia (70 → 7, vuoto → 7); valori di serie; ogni componente con stato vuoto, focus,
  movimento spento. Prova che i predefiniti dei livelli cambiano il punteggio di oggi al massimo di ±5 su annunci finti.
- **Dipende da:** R2.

## R4 — Pannello, Statistiche, Annunci
- **Obiettivo:** pagine dello spec §3.1 (Pannello, Annunci con dettaglio e mappa, confronto, `/statistiche` con
  rinvio da `/risultati`), voto con quadrante ovunque.
- **File:** rotte `index.tsx`, `risultati.tsx` → `statistiche.tsx`, `annunci.tsx`, `annunci_.confronta.tsx`;
  `components/Dashboard/*`, `components/Insights/*`, `components/Jobs/*` tranne i file di R5 e R8 sopra,
  `lib/jobMap.ts`; nuovo `components/Jobs/NewSearch/NewSearchDialog.tsx` (involucro). Backend: F1, F2 (lettura), F7,
  F8, F9, F10, F18 (Annulla via F17), F64 (`jobs/score.py`, `api/routes/jobs.py`, `insights/stats.py`).
- **Test:** `vote` nell'API; conteggi «Tutti» e «Sopra la soglia» con soglia cambiata; ordine «vicino a casa»; limite
  d'età; distribuzione dei voti vuota. E2E: elenco, dettaglio, «Candidati» che resta in Annunci, «Salva» con Annulla,
  mappa, confronto, Statistiche, rinvio da `/risultati`.
- **Dipende da:** R3.

## R5 — Nuova ricerca
- **Priorità alta (critico R4, 06/12/2026):** la lista degli Annunci parte a y=493 contro 253 del prototipo (filtri sempre aperti più avviso «Mancano…»): a 1366x768 si vedono 4 righe prima di scorrere. La barra filtri a menu e le righe compatte del prototipo si fanno qui, non si rimandano.
- **Obiettivo:** costruttore a gruppi, stima, ricerche salvate complete, ferma e rimanda, eventi per fonte.
- **File:** `components/Jobs/NewSearch/*`, `components/Jobs/{JobsSearchBar,SavedSearchTabs,SearchButton,SearchStatus,
  SearchSummary}.tsx`, `searchRun.ts`, `useSearchRun.ts`, `lib/jobFilters.ts`, `hooks/useSavedSearches.ts`. Backend:
  F12–F16 (`jobs/saved_search.py`, `api/routes/saved_searches.py`, nuova `api/routes/search_estimate.py`,
  `api/routes/tasks.py`, `jobs/sources/adzuna.py` e `jooble`).
- **Test:** stima su dati finti con ogni filtro vuoto; ferma (annunci già valutati tenuti), rimanda con Annulla;
  eventi SSE in ordine. E2E: nuova ricerca, salva, duplica, ferma.
- **Dipende da:** R4.

## R6 — CV
- **Obiettivo:** editor a tre colonne e le funzioni F43, F44.
- **File:** `routes/_layout/cv.tsx`, `components/CvStudio/*`, `components/Profile/CvAtsCheck.tsx`. Backend: `cv/*`,
  `api/routes/cv_studio.py`, `roles/rafforza_cv/`.
- **Test:** sezioni nuove vuote; TXT; Duplica/Elimina versioni; «Rendi più concreto» non scrive senza risposta
  (fedeltà); 1–2 pagine. E2E: modifica, azione AI con prima/dopo (provider finto), scarica.
- **Dipende da:** R4.

## R7 — Profilo, Preferenze, primo avvio
- **Obiettivo:** Profilo con Suggerimenti, documenti con Visualizza ed elimina con Annulla, lettura animata;
  Preferenze con salvataggio automatico e campi nuovi; primo avvio in 4 passi.
- **File:** `routes/_layout/profilo.tsx`, `preferenze.tsx`, `components/Profile/*` tranne `CvAtsCheck.tsx`,
  `components/Preferences/*`, `components/Onboarding/*`. Backend: F34–F42 (`documents/*`, `profiles/*`,
  `cv/quality.py` in lettura, `jobs/learning.py` in lettura, nuova rotta dei suggerimenti).
- **Test:** suggerimenti con profilo vuoto; elimina e Annulla entro la scadenza; posizioni dell'OCR; attestati con
  campi vuoti; primo avvio senza AI; memoria del PC non leggibile. E2E: primo avvio, modifica sul posto, Visualizza,
  soglia dalle Preferenze.
- **Dipende da:** R4.

## R8 — Candidature, invii, colloqui, offerte, inserimento a mano, Registro, Aziende, Contatti
- **Obiettivo:** decisione A dello spec: «Confermi l'invio?» sempre, «Da solo» spento di serie; e le funzioni F11,
  F19–F28, F30–F33, F45–F47, F62.
- **File:** rotte `candidature.tsx` (con sottopagine colloquio e offerta), `offerte.tsx`, `obblighi.tsx`,
  `aziende.tsx`, `contatti.tsx`, `importa.tsx`; `components/Applications/*`, `Offers/*`, `Obligations/*`,
  `Companies/*`, `Contacts/*`, `Jobs/AddJobDialog.tsx`, `Settings/ApplicationsSection.tsx`. Backend:
  `applications/*`, `offers/*`, `companies/*`, `contacts/*`, `obligations/journal.py`, `jobs/manual.py`.
- **Test:** il clic non invia mai senza anteprima (restano verdi i test dell'errore 734); «Da solo» spento non invia;
  acceso rispetta 3 al giorno, voto minimo, aziende escluse, stop su CAPTCHA, dati da confermare e documenti
  d'identità; email trattenuta 10 minuti e annullabile; spontanee C invariate; Registro CPI con le voci nuove e
  profilo vuoto. E2E: «Confermi l'invio?», Elimina bozza, Aggiungi (4 schede), Registro.
- **Dipende da:** R5, R6, R7.

## R9 — Impostazioni, Fonti, impara un sito, AI, sicurezza DPAPI, Collegamenti
- **Dal critico R4:** «Spesa AI» (Pannello e barra di stato) arriva con il budget, perché oggi il dato non esiste; agenda del Pannello («Prossimo impegno», «Poi, in agenda», F54).
- **Obiettivo:** 10 sezioni di Impostazioni con rinvii, criteri a 4 livelli, impara un sito, AI e chiavi, livello
  DPAPI (decisione D), F3–F6, F50–F61, F63 (testo Transitous).
- **File:** rotte `settings*.tsx`, `collegamenti.tsx`, `connettori.tsx`; `components/Settings/*` tranne
  `ApplicationsSection.tsx`, `components/Sources/*`, `components/Connectors/*`. Backend: `jobs/rules.py`,
  `core/keyguard.py`, `core/keys.py`, `core/vault.py`, `ai/runner.py`, `ai/models.py` (`AiCall`), `privacy/`
  (tabella dei segnaposto), `jobs/recipe_learn.py` e vicini, `commute/` (solo testo).
- **Sicurezza (decisione D):** prove rosse scritte prima del codice: chiave in chiaro nei log, nei backup, in
  `AiCall`, nelle risposte API, nel Monitor e nei messaggi delle eccezioni → tutte falliscono; il backup contiene solo
  il blob DPAPI; con la cassaforte chiusa ricerche e valutazioni continuano e password dei portali e documenti
  restano chiusi. Revisione dedicata: un secondo `revisore-pr` con incarico solo su segreti e cifratura, in parallelo
  a quello normale; la PR non si unisce con un suo difetto aperto.
- **Test:** livelli → punti dei criteri; affidabilità; registro delle modifiche con Annulla, esportazione e
  importazione; Leggibilità; impara un sito con pausa e CAPTCHA (browser finto). E2E: Impostazioni da tastiera,
  vecchi indirizzi, Valutazione, chiavi con salvataggio automatico.
- **Dipende da:** R5, R6, R7.

## R10 — Monitor, Collaudo (solo grafica), Admin, chiusura
- **Obiettivo:** grafica comune su Monitor, Collaudo e Admin (con `/errori` come linguetta); il Collaudo cambia solo
  nella grafica, la finestra la costruisce la sessione finestra-collaudo. Chiusura del piano.
- **File:** `routes/monitor.tsx`, `components/Monitor/*`, `routes/collaudo.tsx` e `components/Collaudo/*` (solo
  classi e token), `routes/_layout/admin.tsx`, `errori.tsx`, `components/Admin/*`, `components/AgentErrors/*`,
  `components/Pending/*`, `components/UserSettings/*`; F65. Chiusura: `colori.mjs` senza `--conta` (zero colori
  scritti), spec principale (testo delle sezioni dal §17), `docs/roadmap.md`, `docs/architettura.md`,
  `errori-ridisegno.md` riunito, retrospettiva `docs/ottimizzazione/ridisegno.md`.
- **Test:** Admin con Annulla; E2E Monitor e Admin; `check.sh` completo in CI; prova reale del capo sulla sua copia.
- **Dipende da:** R8, R9 e la finestra del collaudo su `main`.
- **Nota della sessione di progettazione (06/12/2026):** il critico di R10 deve vedere la finestra del collaudo dal
  vivo (app avviata, Ollama spento durante le prove come in R1 e poi riacceso), non solo dal codice. Limiti già noti da
  non riaprire: salto da tastiera alla voce successiva e filtro che apre tutti i 16 gruppi
  (`docs/design/migliorie/collaudo.md`).

## Registro di avanzamento

| Tappa | PR | Esito |
|---|---|---|
| R0 | #141 | spec unito il 06/12/2026 |
| R1 | #143 | fatta: token, caratteri, lint dei colori (coppie completate, `--txd` e `--field` schiariti); schermate da rifare con Ollama spento |
| R2 | #147 | fatta: guscio (menu a gruppi, testata, barra di stato, Avvisi, Le mie azioni, Ctrl K ampliato, focus e annuncio di pagina); critico indipendente in `docs/design/migliorie/R2.md` |
| R3 | #152 | fatta: componenti base (voto, livelli, Box, avvisi), soglia come voto, «Da solo», criteri a 4 livelli; critico in `docs/design/migliorie/R3.md` |
| R4 | #156 | fatta: voto negli Annunci e nel dettaglio, Salva con Annulla per annuncio, Pannello e Statistiche, mappa, limite d'età; critico in `docs/design/migliorie/R4.md` (barra filtri e righe → R5, agenda e Spesa AI → R9, Candidati → R8) |
| R5 | #161 | fatta: Nuova ricerca, ricerche salvate complete, ferma e rimanda, eventi per fonte, barra Annunci compatta (F12–F16, migrazione 0106) |
| R6 | #160 | fatta: CV con sezioni nuove, lingue QCER, 1-2 pagine, «Per stampare», TXT, versioni (Duplica, Elimina), ATS con un clic, «Rendi più concreto» con guardia di fedeltà, «Ingrandisci»; critico in `docs/design/migliorie/R6.md` (segnaposto e «risposta tua» → R7, adatta e usa → R8, contatori → R10) |
| R7 | #159 | fatta in parte (resto in R7b): Profilo con Suggerimenti (F34), elimina con Annulla (F35), documento illeggibile con percentuale (F38), Preferenze in due colonne, valuta a menu (F42), consiglio sull'AI al primo avvio (F41); critico in `docs/design/migliorie/R7.md` |
| R9 | #167 | parziale: chiavi in un livello a parte con DPAPI e recupero da `keys.key` illeggibile, spesa AI (barra e Pannello), agenda, criteri e affidabilità a 4 livelli nel punteggio con i livelli di serie che danno i voti di prima; critico in `docs/design/migliorie/R9.md` |
| R9b | #172 | fatta: dieci sezioni di Impostazioni, Valutazione a 4 livelli, Registro delle modifiche (F51) e degli invii al cloud (F55), redazione dei traceback, ritorno dalle chiavi; critico in `docs/design/migliorie/R9b.md` |
| R9c | #176, #198 | fatta in due parti: tabella Fonti, guida degli avvisi email (C34), Collegamenti a riquadri, privacy del registro delle modifiche; critico in `docs/design/migliorie/R9c.md` |
| R9d | #189, #196, #217 | fatta: motivi di scarto e Indeed (F57–F58), Impara un sito backend (F56) e frontend (dalla PR #211, entrata nella #217) |
| R8 | #165 | fatta in parte: Aggiungi a quattro schede (la foto resta sul PC senza ok, errore R8-7), lettera e titolo modificabili prima di «Conferma», «Elimina bozza», «Inviata (segnata da te)» senza solleciti, colonna «Prossimo passo», avviso dopo l'invio, Registro con annunci a mano e candidature fatte fuori; il resto è in R8b; critico in `docs/design/migliorie/R8.md` |
| R7b | #168 | fatta: primo avvio in 4 passi con il CV letto senza AI, lettura animata (F36), attestati completi (F37), «inserito a mano» con Annulla (F39); non fatti: lettura durante il caricamento, esperienze lette senza AI |
| R8b | #170 | fatta: Candidature a due colonne con linguette, «Candidati» che crea solo la bozza, pagine Colloquio e Offerta, nota, tipo ed esito del colloquio, «rispetto al mercato»; il resto in R10(a) |
| R10 | #206, #209, #212, #217, #244 | (a) unite: audit senza email, conferma dalla posta (F24), copia dell'annuncio (F26), «Chi conosco qui», Contatti a due colonne, Registro, «Da solo» con invio diretto, formato date per utente. Unite il 07/12 anche #217 (con la #211: panoramica per azienda, agenzie, CV inviato) e #244 (Monitor, Collaudo, Admin a linguette). Chiusura: migliorie per pagina, errori riuniti, retrospettiva; restano immagini, confronto visivo, voto del critico e prova del capo |

### Orari delle tappe (regola del capo, 06/12/2026)
Ogni tappa ha l'ora di inizio e l'ora di fine prevista, lette con `date`; se una tappa supera la fine prevista si scrive la causa vera e il rimedio.

| Tappa | Inizio | Fine prevista | Fine reale | Causa del ritardo e rimedio |
|---|---|---|---|---|
| R8b (giri di correzione) | 06/12 16:20 | 06/12 19:00 | 06/12 17:37 (unione) | |
| R9b (giri di correzione) | 06/12 16:05 | 06/12 19:15 | 07/12 00:20 (unione) | Giri di CI di circa 30 minuti e conflitti tra unioni in parallelo |
| R9c (prima parte) | 06/12 16:41 | 06/12 23:30 | 06/12 17:05 | |
| R9d | 06/12 17:45 | 06/12 23:00 | | |
| R9d PR1 (motivi di scarto e Indeed) | 06/12 19:45 | 06/12 21:00 | 06/12 21:10 | |
| R10 | 06/12 23:30 | 07/12 04:00 | 07/12 22:35 UTC (unione della #244) | `startup_failure` non visto (circa 3 ore), memoria del PC, CI di circa 30 minuti per giro, coda piena per i blocchi aperti in parallelo, conflitti tra unioni e rifinitura da svuotare; rimedio: CI in bozza con un solo giro e chiusura preparata prima dell'unione di PR1 |
| CI veloce (PR fuori tappa: bozza 1 giro, pronta 3 giri, E2E in 3 parti) | 06/12 16:47 | 06/12 18:30 | 06/12 17:45 | Obiettivo di 10 minuti non raggiunto con la sola divisione degli E2E (pronta 24 minuti, Backend Windows 16): secondo passo, backend diviso in 3 parti e giri dentro lo stesso job |

Stima della regia 04:00 del 07/12 contro l'1:00 di Carlo. Ritardo dovuto a CI di circa 30 minuti per giro, conflitti tra unioni in parallelo e rifinitura da svuotare in R10.

## Punti rinviati dal critico indipendente di R2 (06/12/2026)
Dettaglio e decisioni in `docs/design/migliorie/R2.md`, sezione «Critico indipendente».
- **R3:** selettore del profilo in fondo alla barra laterale (oggi in testata, gli E2E lo cercano); contrasto dei testi
  spenti (etichette di gruppo a 12 px, «Annullata», sottotitoli) da **misurare con uno strumento vero**, non a occhio.
- **R4:** briciole di pane (appena esiste una pagina a due livelli, Annunci o Impostazioni), contatori nelle voci del
  menu (dipendono dal voto), orientamento a pagine lunghe (P5, si risolve con le briciole); la chiamata a
  `useractions.record` per altri tipi di azione oltre al salvataggio dell'annuncio (F17/F18).
- **Dal critico di R3 (R4):** il voto con quadrante e la soglia ancora non compaiono nelle pagine (lista e dettaglio
  mostrano il punteggio su 100); «Salva» deve dare avviso con Annulla e l'azione deve comparire in «Le mie azioni»
  (oggi vuoto); una sola riga di identità in fondo alla barra laterale; quadranti da 20-28 px solo con il numero accanto.
- **R9 (da riferire al capo):** il livello di serie di «Distanza» è «Molto» (20) e non «Conta» (12), per non cambiare il
  punteggio di oggi oltre ±5.
- **R4-R9:** testo base a 14 px, pagina per pagina.
- **R9:** «Spesa AI di dicembre» nella barra di stato (F54).
