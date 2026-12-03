# Rifacimento grafico — piano di implementazione (2026-11-10)

**Stato:** eseguito. M1–M7 unite a `main` il 10 e l'11/11/2026 (ultimo commit: `157ea03`, M6+M7), voci rimandate G6–G34 chiuse il 12/11/2026 (`a15591d`); retrospettive in `docs/ottimizzazione/rifacimento-grafica.md` e `grafica-t5.md`. Le caselle qui sotto non sono state spuntate a posteriori: fa fede questa riga (inventario del 02/12/2026, punto 9).

> **Per chi esegue (agenti):** SOTTO-SKILL RICHIESTA: `superpowers:subagent-driven-development` (consigliata) o
> `superpowers:executing-plans`, una task alla volta. I passi usano le caselle `- [ ]`.

**Obiettivo:** portare il frontend alla direzione A «Grafite e ambra» (solo tema scuro) con il sistema «sai sempre
cosa succede», senza toccare il backend.

**Architettura:** prima i token e i caratteri in `index.css` (ogni pagina eredita colori e caratteri senza essere
toccata), poi i componenti `ui/*` con gli stessi nomi di variante di oggi, poi i componenti nuovi di stato nel guscio
(`_layout.tsx`), infine le pagine a gruppi. Ogni milestone è una PR unita a `main` appena è verde. Nessuna libreria di
animazione: solo CSS (`@keyframes` del catalogo) e `requestAnimationFrame` per i numeri che scorrono.

**Stack:** React 19, Tailwind 4, shadcn/Radix, TanStack Router e Query, sonner, lucide-react,
`@fontsource-variable/ibm-plex-sans`, `@fontsource/ibm-plex-mono`; Vitest (`frontend/tests/unit`), Playwright
(`frontend/tests/*.spec.ts`, `scripts/e2e.sh`), Biome (`bun run lint`).

**Spec:** `docs/superpowers/specs/2026-11-10-rifacimento-grafica.md` (§2 token, §3 componenti, §4 attese,
§5 animazioni, §6 pagine, §7 anti-AI, §8 accessibilità, §9 impatto sul codice, §11 decisioni). Riferimento breve:
`docs/design/guida-stile.md`. Mockup: https://claude.ai/artifact/DUav8gvnioRtboeQ89ztnE (tavole: Pannello A,
Annunci, Candidature, Profilo, Crea CV, Impostazioni, Login, Tel-*, Componenti, Stati).

## Vincoli globali
- Solo tema scuro: nessuna classe `dark`, nessun prefisso `dark:`, `<meta name="color-scheme" content="dark">`.
- Colori solo dai token di §2.1 (esadecimali della tabella A); nessun esadecimale nei componenti e nelle pagine.
- Caratteri nel bundle (fontsource), mai da CDN; pesi 400/500/600, mai 700; nessun testo sotto i 12 px.
- Raggi per ruolo: chip 4 px, controlli 6 px, schede 10 px. Ombra solo sui livelli sovrapposti (§2.4).
- Animazioni 150–300 ms (`count-up` 600, `shimmer` 1,6 s, `pulse-dot` 1,2 s); con `prefers-reduced-motion` tutto a
  0,01 ms e valore finale subito (§5). Niente sfondi animati.
- Ogni attesa ha segnale + testo in italiano + stato finale (§4). Pulsante in attesa = spinner + gerundio, larghezza fissa.
- Testi per l'utente in italiano e concreti (§7); niente emoji, gradienti (tranne shimmer e anello), bagliori.
- Nessun campo obbligatorio: ogni pagina si verifica anche con profilo e preferenze vuoti.
- 390 px: nessuno scorrimento orizzontale, nessun testo tagliato senza `title`; aree tattili ≥ 40 px (regola 190).
- I nomi di variante dei componenti `ui/*` (`default`, `outline`, `ghost`, `destructive`, `link`, `sm`, `lg`, `icon`)
  non cambiano: cambia solo lo stile. Così le pagine non si toccano prima della loro milestone.
- Test senza token: provider finti di `backend/tests/fakes/`; nessun dato reale.
- Ogni PR: branch da `main` aggiornato, `scripts/quick.sh` a ogni passo, `git merge main` e `scripts/check.sh` prima
  dell'apertura; `main` resta sempre verde. Nessuna modifica a `backend/`.
- Prima di ogni PR di pagina: `git log --oneline origin/main --since="1 day ago" -- <file della milestone>`; se la
  sessione cloud (`ccr-*`) sta lavorando su quei file, si passa alla milestone successiva e si torna dopo.

## Punti di attenzione per la revisione
1. Sistema con `prefers-color-scheme: light`: l'app resta scura e leggibile (T1.3).
2. Movimento ridotto: numeri del Pannello, barre e fasi mostrano subito il valore finale (T2.3, T2.4).
3. Profilo e preferenze vuoti: stati vuoti con un'azione, nessuna scheda vuota, nessun errore in console (T6.1, T6.3).
4. Backend spento o riavviato: striscia «Senza connessione al server», azioni di scrittura disabilitate con il motivo,
   dati già caricati ancora visibili (T3.3).
5. Nomi lunghi a 390 px (titolo di annuncio di 90 caratteri, email di 40 nella barra laterale): a capo o `title`,
   nessuno scorrimento (T4.1, T5.1).

## Strumenti di verifica (comuni a tutte le milestone)
- `scripts/design/contrasti.mjs` (T1.1): legge i token di `index.css` e stampa i rapporti WCAG delle coppie di §2.1.
  Esito atteso: ogni riga «ok».
- `scripts/design/screenshot.mjs` (T1.1): `node scripts/design/screenshot.mjs --out=<cartella> [--only=/annunci,/cv]
  [--vuoto]` con l'ambiente di prova (`scripts/design/env-design.sh`: porte 8010/5174, DB `design.db`, mai la 8000):
  ogni route × 1366×768 e 390×844, profilo pieno (o vuoto con `--vuoto`), barra laterale aperta sul telefono; stampa
  per ogni schermata `overflow`, i testi tagliati senza `title`, l'altezza. Esito atteso: `overflow: no` ovunque.
- Screenshot «prima»: `tmp/audit/design-prima/` (47 PNG, fase 0). «Dopo»: `tmp/audit/design-dopo/<milestone>/`,
  non committati; solo M7 committa una selezione in `docs/design/verifica/` (≤ 12 PNG, ≤ 150 kB l'uno).
- Grep anti-AI (§7): `grep -rn "gradient\|shadow-xl\|shadow-2xl\|dark:\|Nessun dato\|Inserisci qui" frontend/src`
  → 0 risultati fuori da `ui/skeleton.tsx`. Emoji: `node -e` con `/\p{Extended_Pictographic}/u` sui sorgenti → 0.
- Ordine di confronto per ogni pagina: screenshot «prima» → tavola del mockup → screenshot «dopo».

---

## M1 — Fondamenta e token (PR 1)

**File:** `frontend/src/index.css` (token in `:root`, `@theme inline`, raggi, `@keyframes`, `prefers-reduced-motion`),
`frontend/src/main.tsx` (import dei caratteri, via `ThemeProvider`), `frontend/index.html` (`color-scheme`),
`frontend/package.json` (`+ @fontsource-variable/ibm-plex-sans`, `+ @fontsource/ibm-plex-mono`, `− next-themes` se
non usato altrove), `components/theme-provider.tsx` e `components/Common/Appearance.tsx` (eliminati),
`components/Settings/GeneralSection.tsx` e `settingsFields.ts` (via `ThemeChoice`/`THEMES`), `components/ui/sonner.tsx`
(via `useTheme`, `theme="dark"`, posizione `bottom-right` e `top-center` sotto `sm`), i 16 file con `dark:`
(`grep -rl "dark:" frontend/src`), nuovi `scripts/design/{contrasti.mjs,screenshot.mjs,inspect.mjs,env-design.sh,
start-design.sh,stop-design.sh}` (da `tmp/audit/`, senza segreti: la password di prova viene da `AUDIT_PASSWORD`).
**Test:** nuovo `frontend/tests/unit/tema.test.ts`; `frontend/tests/user-settings.spec.ts` (via `chooseTheme` e la
verifica della classe `dark`); `frontend/tests/unit/interfaccia-telefono.test.tsx` (voce «Aspetto» → «Impostazioni»);
`frontend/tests/login.spec.ts` (+ un caso con `colorScheme: "light"`).
**Interfacce prodotte:** token CSS di §2.1; classi `animate-fade-in`, `animate-rise`, `animate-list-in` (con
`--i` per il ritardo), `animate-bar-fill`, `animate-press`, `animate-check-pop`, `animate-shimmer`, `animate-pulse-dot`,
`animate-drawer`; variabili `--radius-chip: 4px`, `--radius-control: 6px`, `--radius-card: 10px`; `font-sans` = Plex
Sans, `font-mono` = Plex Mono.

### T1.1 Strumenti di verifica nel repo
- [ ] Copia `contrasti.mjs`, `inspect.mjs`, `design-prima.mjs` (rinominato `screenshot.mjs`, con `--out`, `--only`,
  `--vuoto`) ed `env-design.sh`/`start-design.sh`/`stop-design.sh` in `scripts/design/`; percorsi relativi al repo.
- [ ] `contrasti.mjs` legge i token da `frontend/src/index.css` (regex `--nome: #hex`) invece delle tabelle fisse.
- [ ] Esegui `node scripts/design/contrasti.mjs` su `main`: atteso «file senza token della direzione A» (fallisce finché T1.2 non esiste).
- [ ] Commit «Rifacimento grafica M1: strumenti di verifica in scripts/design».

### T1.2 Token, caratteri, raggi, catalogo delle animazioni
- [ ] Test `tema.test.ts`: legge `index.css` e verifica `--primary: #E9A83B`, `--ai: #5CC9BE`, `--background: #141311`,
  `--radius-chip: 4px`, `--radius-control: 6px`, `--radius-card: 10px`, assenza di `.dark {` e di `@custom-variant dark`,
  presenza di `prefers-reduced-motion` e dei 9 `@keyframes` (`fade-in rise list-in bar-fill check-pop shimmer global-bar
  pulse-dot drawer`); legge `main.tsx` e verifica `@fontsource-variable/ibm-plex-sans` e `@fontsource/ibm-plex-mono`.
- [ ] Esegui `bun run test tests/unit/tema.test.ts`: atteso FAIL.
- [ ] Scrivi i token di §2.1 in `:root`, `@theme inline` con i raggi per ruolo e i caratteri, i `@keyframes` di §5, la
  regola `@media (prefers-reduced-motion: reduce) { *, ::before, ::after { animation-duration: .01ms !important;
  transition-duration: .01ms !important; scroll-behavior: auto !important } }`; installa i caratteri con `bun add`.
- [ ] `bun run test tests/unit/tema.test.ts` → PASS; `node scripts/design/contrasti.mjs` → tutte «ok».
- [ ] Commit «Rifacimento grafica M1: token della direzione A, caratteri Plex, animazioni».

### T1.3 Rimozione del tema chiaro
- [ ] E2E in `login.spec.ts`: contesto con `colorScheme: "light"`, atteso `body` con `background-color: rgb(20, 19, 17)`
  e `html` senza classe `dark`; in `user-settings.spec.ts` togli `chooseTheme` e la verifica della classe; in
  `interfaccia-telefono.test.tsx` la voce «Aspetto» diventa «Impostazioni».
- [ ] Elimina `theme-provider.tsx`, `Appearance.tsx`, `ThemeChoice`/`THEMES`, l'import in `main.tsx`, `next-themes`;
  `sonner.tsx` con `theme="dark"`; `index.html` con `<meta name="color-scheme" content="dark">`; sostituisci ogni
  `dark:x` con `x` (o toglilo se la variante scura era già il valore base) nei 16 file.
- [ ] `grep -rn "dark:\|useTheme\|next-themes" frontend/src` → 0; `scripts/quick.sh` → verde;
  `scripts/e2e.sh login user-settings` → verde.
- [ ] Commit «Rifacimento grafica M1: solo tema scuro».

**Verifica nel browser:** `screenshot.mjs --only=/,/annunci,/login` a 1366 e 390: colori e caratteri nuovi, nessun
testo chiaro su fondo chiaro, `overflow: no`. Confronto con `design-prima/` (la disposizione resta quella vecchia: va
bene, cambia in M3–M7).
**Rischi:** un `dark:` tolto male lascia un colore chiaro (lo rivela lo screenshot); `AppSidebar.tsx` e
`preferenze.tsx` sono tra i 16 file ed è dove lavora la sessione cloud → PR aperta e unita lo stesso giorno;
`next-themes` potrebbe servire a `sonner` (si tiene solo se il build lo richiede).

## M2 — Componenti base (PR 2)

**File:** `components/ui/{button,loading-button,input,select,badge,card,table,tabs,dialog,sheet,alert-dialog,progress,
skeleton,alert,empty,sidebar,tooltip,toggle-group,separator}.tsx`; `components/Common/{DataTable,EmptyState,
DisabledHint,PageState}.tsx`; nuovi `components/Common/{PageHeader,CountUp,Phases,StatusBadge}.tsx`; nuova route
`routes/_layout/componenti.tsx` (tavola dei componenti, visibile solo con i dettagli tecnici accesi: stesso
interruttore di `Common/Technical.tsx`; `/componenti` altrimenti rimanda a `/`).
**Test:** nuovi `tests/unit/componenti.test.tsx`, `tests/unit/count-up.test.tsx`; `tests/devmode.spec.ts`
(+ apertura di `/componenti`); `tests/unit/interfaccia-telefono.test.tsx` (aree tattili).
**Interfacce prodotte:** `Button` con `pending?: boolean` e `pendingLabel?: string` (spinner 14 px, `aria-busy`,
larghezza fissata con `min-width` misurata al primo render); `Badge` con `tone: "neutral"|"info"|"primary"|"success"
|"warning"|"destructive"|"ai"` e `variant="count"` (mono); `StatusBadge({ status })` con la mappa degli stati di
candidatura di §3; `PageHeader({ title, subtitle, actions, tabs? })`; `CountUp({ value, duration = 600, format })`;
`Phases({ items: { label, state: "done"|"running"|"pending"|"error", detail? }[] })`; `Skeleton` con `delay=150`
e `minVisible=300`; `Progress` con `indeterminate` e `label`.

### T2.1 Pulsanti, campi, badge, schede
- [ ] Test `componenti.test.tsx`: `Button pending pendingLabel="Salvo…"` → testo «Salvo…», `aria-busy="true"`,
  `disabled`; `Button variant="outline"` ha classe con `border-border-strong`; `Badge tone="ai"` contiene l'icona
  `sparkles` e classe `bg-ai-soft`; `StatusBadge status="colloquio"` → tone `primary`, testo «Colloquio»;
  `Card` con `title` e `action` li mette nella stessa riga (`role="heading"` h2 e il pulsante fratello).
- [ ] `bun run test tests/unit/componenti.test.tsx` → FAIL.
- [ ] Riscrivi gli stili in `button.tsx` (varianti e misure di §3, `press` al clic, anello di focus), `loading-button.tsx`
  (usa `pending`), `input.tsx`/`select.tsx` (superficie 2, bordo forte, focus primario, altezza 36/40 `touch:`),
  `badge.tsx` + `StatusBadge.tsx`, `card.tsx` (superficie 1, bordo, raggio 10, titolo+azione).
- [ ] Test → PASS; `scripts/quick.sh` → verde. Commit «Rifacimento grafica M2: pulsanti, campi, badge, schede».

### T2.2 Tabelle, linguette, finestre, avvisi, stati vuoti, skeleton, avanzamento
- [ ] Test in `componenti.test.tsx`: `DataTable` con 3 righe ha intestazioni con classe `uppercase` e righe alte
  `h-11`; `Tabs variant="underline"` ha l'indicatore con `transition-transform`; `EmptyState` richiede `title`,
  `description`, `action` e rende un solo pulsante; `Skeleton` non è nel DOM prima di 150 ms (fake timers) e resta
  almeno 300 ms; `Progress indeterminate label="Cerco nuove fonti…"` ha `role="progressbar"` senza `aria-valuenow`
  e mostra il testo.
- [ ] Test → FAIL; implementa in `table.tsx`, `DataTable.tsx` (elenco a due righe sotto `md`), `tabs.tsx` (due
  varianti), `dialog.tsx`/`sheet.tsx`/`alert-dialog.tsx` (misure, ombra forte, bordo forte, velo `--overlay`),
  `alert.tsx` (bordo sinistro 3 px, icona, azione), `empty.tsx`/`EmptyState.tsx`, `skeleton.tsx` (shimmer),
  `progress.tsx` (lineare 4 px, indeterminata, anello `Ring` 16/20 px), `tooltip.tsx` (`fade-in`).
- [ ] Test → PASS; `scripts/quick.sh`. Commit «Rifacimento grafica M2: tabelle, linguette, finestre, avvisi, skeleton».

### T2.3 `CountUp`, `Phases`, `PageHeader`
- [ ] Test `count-up.test.tsx`: con `matchMedia("(prefers-reduced-motion: reduce)").matches = true` il testo è subito
  «1.234»; senza, dopo 600 ms (fake timers + rAF finti) è «1.234» e prima è minore; `format` riceve il numero.
  `Phases` rende per ogni voce l'icona giusta (`check`, spinner, cerchio vuoto, `x`) e `aria-current="step"` su
  `running`. `PageHeader` rende `h1` con il titolo, la riga muta e le azioni a destra.
- [ ] Test → FAIL; implementa `CountUp.tsx` (rAF, ease-out, `tabular-nums`), `Phases.tsx`, `PageHeader.tsx`.
- [ ] Test → PASS. Commit «Rifacimento grafica M2: CountUp, Phases, PageHeader».

### T2.4 Tavola dei componenti
- [ ] E2E `devmode.spec.ts`: con i dettagli tecnici accesi `/componenti` mostra l'h1 «Componenti» e un pulsante
  «In attesa» con `aria-busy`; con i dettagli spenti rimanda a `/`; con `reducedMotion: "reduce"` il numero di prova
  vale subito «1.234».
- [ ] Implementa `routes/_layout/componenti.tsx` con la stessa sequenza della tavola «Componenti» del mockup
  (pulsanti e stati, campi, badge, righe, avvisi, skeleton, avanzamento, fasi).
- [ ] `scripts/e2e.sh devmode` → verde; `scripts/check.sh` → verde (tutte le pagine usano `ui/*`).
- [ ] Commit «Rifacimento grafica M2: tavola /componenti».

**Verifica nel browser:** `screenshot.mjs --only=/componenti` a 1366 e 390 contro la tavola «Componenti»;
`--only=/annunci,/candidature` per vedere che le pagine vecchie non si rompono con i nuovi `ui/*`.
**Rischi:** `ui/*` è usato ovunque: un cambio di altezza o di `display` sposta le pagine vecchie → `check.sh`
completo prima dell'unione (regole 195–196); `sidebar.tsx` di shadcn è lungo: si cambiano solo i token e le
misure, la logica di apertura resta per M4.

## M3 — Sistema «sai sempre cosa succede» e guscio (PR 3)

**File:** `routes/_layout.tsx` (intestazione a due righe, `GlobalProgress`, `OfflineBanner`, `StatusBar` al posto di
`Footer`), `components/Common/Footer.tsx` (eliminato), nuovi `components/Common/{GlobalProgress,SaveIndicator,
StatusBar,OfflineBanner,LockScreen}.tsx`, nuovo `hooks/useSaveStatus.ts` (stato `idle|saving|saved|error` + ora),
nuovo `hooks/useOnline.ts`; `hooks/useAutosave.ts` e `autosave.ts` esistono già: `useSaveStatus` ne espone lo stato,
non li riscrive. `components/Common/VaultGate.tsx` (usa `LockScreen`), `ErrorComponent.tsx`, `NotFound.tsx`, `PageState.tsx`,
`components/Tasks/{ActivityButton,TaskProgress}.tsx` e `runningTask.ts` (anello + conteggio, pannello con fasi,
tempo stimato, «Annulla», badge «n finite»), `components/Assistant/*` (apertura dall'icona nell'intestazione in un
`Sheet` di 480 px; la bolla sparisce), `components/Notes/*` e `Notifications/*` (solo l'icona nell'intestazione).
**Test:** nuovi `tests/unit/{save-indicator,offline-banner,global-progress}.test.tsx`; `tests/progress.spec.ts`,
`tests/robustness.spec.ts`, `tests/assistant.spec.ts`, `tests/notes.spec.ts`, i test che cercano «SearchJob - 2026»
(`grep -rln "SearchJob - 2026" frontend/tests`) → barra di stato `role="status"` con «Pronto».
**Interfacce prodotte:** `useSaveStatus()` → `{ status, savedAt, mark(status) }`; `SaveIndicator({ status, savedAt,
onRetry })` con i testi «Salvataggio…», «Salvato alle HH:MM», «Non salvato · Riprova»; `LockScreen({ onUnlock })`;
`StatusBar` legge `runningTask` e `useSaveStatus`; `OfflineBanner` ascolta gli errori di rete del client (`onError`
di TanStack Query) e il `fetch` di `/health`.

### T3.1 Barra globale, barra di stato, indicatore di salvataggio
- [ ] Test `global-progress.test.tsx`: con `useIsFetching` = 1 (mock) la barra è visibile con `role="progressbar"`
  e `aria-label="Caricamento"`; a 0 sparisce dopo 400 ms. `save-indicator.test.tsx`: `status="saving"` → «Salvataggio…»
  con `aria-live="polite"`; `saved` con `savedAt` 14:32 → «Salvato alle 14:32» in `font-mono`; `error` → «Non salvato ·
  Riprova» con pulsante che chiama `onRetry`.
- [ ] Test → FAIL; implementa `GlobalProgress.tsx` (2 px, `global-bar`, anche sul cambio route con `useRouterState`),
  `StatusBar.tsx` (24 px, «Pronto» / attività in corso, ultimo salvataggio, puntino «Collegato»; nascosta sotto `md`),
  `useSaveStatus.ts`, `SaveIndicator.tsx`; `_layout.tsx` monta i tre e toglie `Footer`.
- [ ] Test → PASS; aggiorna i test che cercavano il footer; `scripts/quick.sh`.
- [ ] Commit «Rifacimento grafica M3: barra globale, barra di stato, indicatore di salvataggio».

### T3.2 Centro attività con fasi, schermo della cassaforte, errori di pagina
- [ ] E2E `progress.spec.ts`: avviata una ricerca con i provider finti, il pulsante «Attività» mostra l'anello e «1»;
  il pannello elenca «Ricerca annunci» con una barra, un testo di fase e, se il task lo espone, «circa N min»; a fine
  task compare il badge «1 finita». E2E nuovo in `robustness.spec.ts`: con la cassaforte chiusa la pagina mostra
  «Cassaforte chiusa», il campo password e «Apri»; con una password sbagliata «Password non corretta»; con una pagina
  che fallisce (route mock 500) compare «Non riesco a caricare …» con «Riprova» che rifà la chiamata.
- [ ] Implementa `ActivityButton.tsx`/`TaskProgress.tsx` (anello `Ring`, `Phases` dai `steps` del task, «Annulla» se
  `cancellable`), `LockScreen.tsx` + `VaultGate.tsx` (barra laterale attenuata, non nascosta), `ErrorComponent.tsx` e
  `PageState.tsx` (riquadro inline con causa, «Riprova», «Dettagli» solo con i dettagli tecnici), `NotFound.tsx`
  (icona, «Pagina non trovata», «Torna al Pannello»).
- [ ] `scripts/e2e.sh progress robustness` → verde. Commit «Rifacimento grafica M3: Centro attività, cassaforte, errori».

### T3.3 Striscia «senza connessione»
- [ ] Test `offline-banner.test.tsx`: dopo un errore di rete compare «Senza connessione al server. Riprovo tra 5 s…»
  e il conto scende con i fake timers; «Riprova ora» chiama subito `/health`; al ritorno la striscia sparisce e sonner
  riceve «Connessione ripristinata». E2E in `robustness.spec.ts`: `page.route("**/api/**", r => r.abort())` dopo il
  caricamento del Pannello → la striscia è visibile, i numeri già caricati restano, «Avvia ricerca» è disabilitato con il
  motivo «Senza connessione».
- [ ] Test → FAIL; implementa `OfflineBanner.tsx` (stato esposto da `hooks/useOnline.ts`: `useOnline() → { online,
  retryIn, retryNow }`) e il motivo «Senza connessione» passato a `DisabledHint` nei pulsanti di scrittura.
- [ ] Test → PASS; `scripts/e2e.sh robustness`. Commit «Rifacimento grafica M3: striscia senza connessione».

### T3.4 Assistente nel pannello laterale
- [ ] E2E `assistant.spec.ts`: l'icona «Assistente» nell'intestazione apre un pannello laterale con l'h2 «Assistente»;
  il Funnel del Pannello resta interamente visibile (nessun elemento `position: fixed` sopra il contenuto); Esc chiude.
- [ ] Sposta l'apertura in `_layout.tsx` (`Sheet` 480 px, tutto schermo sotto `lg`), elimina la bolla.
- [ ] `scripts/e2e.sh assistant notes` → verde; `scripts/check.sh` → verde (il guscio è condiviso da tutto).
- [ ] Commit «Rifacimento grafica M3: Assistente nel pannello laterale».

**Verifica nel browser:** Pannello con una ricerca in corso (provider finti) e con la cassaforte chiusa, a 1366 e 390,
contro la tavola «Stati»; barra di stato visibile a 1366, assente a 390.
**Rischi:** `_layout.tsx`, `ActivityButton.tsx` e `TaskProgress.tsx` sono toccati dai lavori sull'avanzamento (A0,
sessione cloud): `git merge main` prima di iniziare e PR chiusa entro un giorno; le `props` di `TaskProgress` non
cambiano nome; `OfflineBanner` non deve scattare sui 401/403 (solo errori di rete e 5xx ripetuti).

## M4 — Pagine, gruppo A: navigazione, accesso, Pannello (PR 4)

**File:** `components/Sidebar/{AppSidebar,Main,User}.tsx`, `components/ui/sidebar.tsx` (modalità icone 56 px tra
`md` e `lg` con tooltip, cassetto 300 px con velo e «Chiudi» sotto `md`), `components/Common/{ProfileSwitcher,
ProfileSelect}.tsx` (combobox con avatar e ruolo), `components/Common/AuthLayout.tsx`, `routes/{login,signup,
recover-password,reset-password}.tsx`, `routes/_layout/index.tsx`, `components/Dashboard/*` (riquadri numerici con
`CountUp`, «Da fare oggi», «Attività in corso», «Andamento» con `--chart-*`, «Imbuto», «Migliori annunci nuovi»,
«Mansioni»; `SystemStatus.tsx` e le chiavi API si spostano in `components/Settings/SystemSection.tsx`, sezione
«sistema» di `routes/_layout/settings.$section.tsx`), `components/ui/chart.tsx` (token dei grafici, tooltip).
**Test:** `tests/login.spec.ts` (h1 «Accesso a SearchJob», «Accedo…» in attesa), `tests/sign-up.spec.ts`,
`tests/menu.spec.ts` (cassetto: «Chiudi», Esc, velo; a 1024 px voci con tooltip), `tests/dashboard.spec.ts`
(`stato-sistema` non c'è più nel Pannello; avviso «Manca la chiave AI» solo senza chiave), `tests/settings.spec.ts`
(`stato-sistema` e chiavi in Impostazioni → Sistema), `tests/unit/dashboard-keys.test.ts`,
`tests/unit/interfaccia-telefono.test.tsx`.

### T4.1 Barra laterale e intestazione
- [ ] E2E `menu.spec.ts`: a 390 px il pulsante «Menu» apre il cassetto (`role="dialog"`), «Chiudi» ed Esc lo chiudono;
  l'email lunga «nome.cognome.lunghissimo@esempio-azienda.it» nel piè del cassetto va a capo (nessun `overflow`);
  a 1024×768 le voci mostrano solo l'icona e `hover` su «Annunci» mostra il tooltip «Annunci».
- [ ] Implementa la barra (gruppi con etichetta, voce attiva primario tenue + barra 2 px, «Impostazioni» e «Utenti» nel
  gruppo «Sistema», profilo e menu utente in fondo) e l'intestazione a due righe con `PageHeader` nelle pagine già
  pronte (`index.tsx`); `ProfileSwitcher` combobox.
- [ ] `scripts/e2e.sh menu` → verde. Commit «Rifacimento grafica M4: barra laterale e intestazione».

### T4.2 Accesso, registrazione, recupero
- [ ] E2E `login.spec.ts`: h1 «Accesso a SearchJob», il pulsante «Accedi» durante la chiamata mostra «Accedo…» con
  `aria-busy`; nessun pulsante del tema; a 390 px una sola colonna e `overflow: no` (usa `inspect`).
- [ ] Implementa `AuthLayout.tsx` (colonna di 400 px; fascia a sinistra solo da `lg` con le tre righe di stato di §6)
  e le quattro route con `Button pending`.
- [ ] `scripts/e2e.sh login sign-up` → verde. Commit «Rifacimento grafica M4: pagine di accesso».

### T4.3 Pannello
- [ ] E2E `dashboard.spec.ts`: il riquadro «Candidature inviate» ha il numero in `font-mono`/`tabular-nums`; con
  `reducedMotion: "reduce"` il valore è subito quello finale; `stato-sistema` non esiste nel Pannello; senza chiave AI
  compare l'avviso inline «Manca la chiave AI» con il link «Aggiungi in Impostazioni»; `settings.spec.ts`: sezione
  «Sistema» con `stato-sistema` e le chiavi.
- [ ] Implementa le cinque righe del Pannello di §6 (griglia 12 colonne, riquadri 96 px, `CountUp`, `Phases` nelle
  attività, grafico con `--chart-*` e tooltip, imbuto con `bar-fill`), sposta `SystemStatus` e le chiavi in
  `SystemSection.tsx`.
- [ ] `scripts/e2e.sh dashboard settings` → verde; `scripts/check.sh`. Commit «Rifacimento grafica M4: Pannello».

**Verifica nel browser:** `screenshot.mjs --only=/,/login` a 1366 e 390 (+ `--vuoto`: Pannello senza dati → stati
vuoti con azione, nessuna scheda vuota) contro le tavole «Pannello», «Login», «Tel-Pannello», «Tel-Menu»; a 1024 px
barra a icone.
**Rischi:** `AppSidebar.tsx` e `index.tsx` sono i file più toccati dalla sessione cloud (13 e 12 commit in due
giorni): PR di un giorno, aperta subito dopo `git merge main`; lo spostamento di `stato-sistema` cambia due E2E che
la cloud potrebbe modificare in parallelo → si unisce per primi e si avvisa nel titolo della PR.

## M5 — Pagine, gruppo B: Annunci e Candidature (PR 5)

**File:** `routes/_layout/annunci.tsx`, `components/Jobs/*` (riga 56 px con punteggio in quadrato 36 px, pannello di
dettaglio a destra / `Sheet` sotto `lg`, filtri segmentati con conteggi, finestra «Aggiungi annuncio», scheda «Ricerca
in corso» con `CountUp` dei conteggi, `SourcesPanel.tsx` nella linguetta «Fonti»), `routes/_layout/{candidature,
risultati,offerte}.tsx` (le tre route rendono lo stesso `ApplicationsPage` con la vista attiva: Elenco · Bacheca ·
Risultati · Offerte; gli URL restano), `components/Applications/*`, `components/Offers/*`, `components/Insights/*`.
**Test:** `tests/{jobs,search,annunci-scartati,jobs-labels,sources-find,applications,board,offers,offerte-bozza,
insights,actions}.spec.ts` (il clic su un annuncio apre il pannello invece di cambiare pagina; filtri come `role="tab"`
con «Scartati 2»; viste delle Candidature come linguette); `tests/unit/{pagine-candidature.test.tsx,
annunci-scartati.test.ts,board.test.ts}`.

### T5.1 Annunci: elenco denso e dettaglio
- [x] E2E `jobs.spec.ts`: 10 annunci stanno in 768 px di altezza senza scorrere la pagina (l'elenco scorre da sé);
  il clic sulla riga apre il dettaglio a destra (1366) o a tutto schermo (390) con «Candidatura veloce», «Scarta»,
  «Apri l'annuncio»; un titolo di 90 caratteri a 390 px va a capo (`inspect` → nessun testo tagliato); «Aggiungi
  annuncio» apre una finestra.
- [x] Implementa righe, pannello, filtri, finestra; `annunci.tsx` con `PageHeader` («Ultima ricerca: oggi 08:10 · 12 nuovi»).
- [x] `scripts/e2e.sh jobs annunci-scartati jobs-labels` → verde. Commit «Rifacimento grafica M5: Annunci, elenco e dettaglio».

### T5.2 Ricerca in corso e fonti
- [x] E2E `search.spec.ts`: dopo «Avvia ricerca» la scheda «Ricerca in corso» in cima mostra «fonti 1 di N» e i
  conteggi che cambiano (provider finti), poi il toast «Ricerca finita: … nuovi» con «Vedi»; `sources-find.spec.ts`:
  la linguetta «Fonti» elenca nome, stato, ultimo giro in mono e interruttore.
- [x] Implementa la scheda con `CountUp` e `Progress`, la linguetta «Fonti».
- [x] `scripts/e2e.sh search sources-find` → verde. Commit «Rifacimento grafica M5: ricerca in corso e fonti».

### T5.3 Candidature con quattro viste
- [x] E2E `applications.spec.ts`: h1 «Candidature», riga muta «N inviate · N risposte · N colloqui», linguette
  `role="tab"` Elenco · Bacheca · Risultati · Offerte; la colonna «Inviata il» è in mono senza andare a capo a 1366;
  gli stati hanno badge con colori diversi (`StatusBadge`); «Serve il tuo intervento» è un avviso con tono attenzione e
  un'azione; `/risultati` e `/offerte` aprono la vista giusta.
- [x] Implementa `ApplicationsPage` con `DataTable`, viste, dettaglio in `Sheet`, bacheca con contatori, offerte a
  schede di confronto (due per riga).
- [x] `scripts/e2e.sh applications board offers offerte-bozza insights actions` → verde; `scripts/check.sh`.
- [x] Commit «Rifacimento grafica M5: Candidature con quattro viste».

**Verifica nel browser:** `screenshot.mjs --only=/annunci,/candidature,/offerte` a 1366 e 390 (+ una ricerca in corso)
contro «Annunci», «Candidature», «Tel-Annunci»; altezza di `/annunci` a 1366 ≤ 2000 px (prima 5633).
**Rischi:** la PR più grande; `annunci.tsx`, `candidature.tsx` e `SourcesPanel.tsx` sono file caldi della cloud → se
al `git merge main` i conflitti non sono banali si divide in due PR (5a Annunci, 5b Candidature); i test E2E che
navigano a `/annunci/<id>` cambiano in apertura del pannello.

## M6 — Pagine, gruppo C: Profilo, Crea CV, Preferenze (PR 6)

> M6 e M7 unite in un'unica PR su decisione del proprietario, 11/11/2026.

**File:** `routes/_layout/profilo.tsx`, `components/Profile/*` (completezza con `bar-fill` e «Mancano: …», avviso «CV
non aggiornato» con «Rigenera», scheda a sezioni con righe 48 px e badge «da te»/«AI», archivio a destra con zona di
trascinamento sobria, linguette in fondo: Storie, Banca risposte, Lettera, Competenze richieste),
`routes/_layout/cv.tsx`, `components/CvStudio/*` (tre colonne 360 / flessibile / 320 che vanno a capo sotto `xl`,
anteprima A4 in scala con bordo, `SaveIndicator` accanto all'h1 al posto del pulsante «Salvato», `Phases` sotto «Genera
PDF e DOCX»), `routes/_layout/preferenze.tsx`, `components/Preferences/*` (`max-w-[760px]`, campi di larghezza fissa,
chip di scelta, salvataggio automatico con `useSaveStatus`, «Annulla modifiche» secondario, «Azzera tutto» fantasma).
**Test:** `tests/{profile,profile-sheet,profile-manual,documents,cv-studio,presets,commute,courses,onboarding,
manage-profiles}.spec.ts` (`getByRole("button", { name: "Salvato" })` → `getByText(/Salvato alle/)`; «Salva» delle
Preferenze → salvataggio automatico e «Annulla modifiche»); `tests/unit/{scheda-a-mano.test.ts,autosave.test.ts,
procedura-preferenze-fonti.test.tsx,pages-logic.test.ts}`.

### T6.1 Profilo
- [x] E2E `profile.spec.ts`: h1 = nome del profilo, ruolo in riga muta; barra di completezza con «Mancano: …»; ogni
  sezione ha «Modifica» e «+ Aggiungi»; con un profilo vuoto ogni sezione mostra lo stato vuoto con un'azione e la
  console non ha errori (`page.on("pageerror")`); a 390 px archivio sotto la scheda, `overflow: no`.
- [x] Implementa la disposizione di §6 (due colonne da `lg`, righe 48 px, badge di provenienza, archivio).
- [x] `scripts/e2e.sh profile profile-sheet profile-manual documents manage-profiles` → verde.
- [x] Commit «Rifacimento grafica M6: Profilo».

### T6.2 Crea CV
- [x] E2E `cv-studio.spec.ts`: a 1366 `document.documentElement.scrollWidth === clientWidth` (prima 2221 px); accanto
  all'h1 «Crea CV» c'è «Salvato alle HH:MM» dopo una modifica; «Genera PDF e DOCX» mostra le fasi «Impagino»,
  «Controllo di fedeltà», «PDF», «DOCX» e alla fine «Pronto: … · Scarica»; a 390 px le tre colonne sono una sotto l'altra.
- [x] Implementa le colonne con `min-width` e `flex-wrap`, l'anteprima in scala (`transform: scale()` su un foglio
  di 794 px), `SaveIndicator`, `Phases`.
- [x] `scripts/e2e.sh cv-studio presets` → verde. Commit «Rifacimento grafica M6: Crea CV».

### T6.3 Preferenze
- [x] E2E `commute.spec.ts`/`onboarding.spec.ts` (dove toccano le Preferenze): cambiare un campo mostra «Salvataggio…»
  poi «Salvato alle …» senza premere nulla; «Annulla modifiche» riporta i valori; con preferenze vuote nessun campo è
  segnato come obbligatorio e la pagina si salva lo stesso; a 390 px `overflow: no`.
- [x] Implementa la griglia dei campi, i chip di scelta, l'autosalvataggio (debounce 800 ms) con `useSaveStatus`.
- [x] `scripts/e2e.sh commute onboarding courses` → verde; `scripts/check.sh`. Commit «Rifacimento grafica M6: Preferenze».

**Verifica nel browser:** `screenshot.mjs --only=/profilo,/cv,/preferenze` a 1366 e 390, pieno e `--vuoto`, contro
«Profilo», «Crea CV», «Tel-Profilo».
**Rischi:** `preferenze.tsx` (15 commit) e `profilo.tsx` (12) sono i file più caldi della cloud: si cambia solo JSX
e classi, non la logica dei dati, e la PR si unisce lo stesso giorno; l'autosalvataggio delle Preferenze cambia il
comportamento (niente «Salva»): i test che premevano «Salva» vanno letti uno per uno.

## M7 — Pagine restanti e verifica visiva finale (PR 7)

> M6 e M7 unite in un'unica PR su decisione del proprietario, 11/11/2026.

**File:** `routes/_layout/{aziende,contatti,obblighi,settings,settings.index,settings.$section,collegamenti,
connettori,admin,errori}.tsx` con `components/{Companies,Contacts,Obligations,Settings,Connectors,Admin,
AgentErrors}/*` (disposizioni di §6: menu delle Impostazioni con voce attiva e `max-w-[760px]`, «Scegli file» come
pulsante secondario con il nome accanto, griglie di schede per Collegamenti e Connettori, tabella 44 px per Utenti,
filtro segmentato per Errori, timeline per Obblighi); `docs/design/verifica-rifacimento.md` (prima/dopo di ogni
pagina, lista di controllo §7 e §8 firmata), `docs/design/verifica/*.png` (≤ 12), `docs/ottimizzazione/
rifacimento-grafica.md` (consumo delle 7 PR), `docs/ottimizzazione/errori.md` (errori nuovi).
**Test:** `tests/{companies,contacts,obligations,settings,user-settings,connectors,admin,expert,devmode,mail-gmail,
notes}.spec.ts`; `tests/unit/{settings-logic.test.ts,italian-text.test.ts,messages.test.ts}`.

### T7.1 Pagine di servizio
- [x] E2E (uno per pagina, nel file esistente): h1 e riga muta presenti; il controllo nativo `input[type=file]` delle
  Impostazioni non è visibile e c'è il pulsante «Scegli file»; nel menu delle Impostazioni la voce attiva ha
  `aria-current="page"`; «Prepara 2 selezionate» con il conteggio e il motivo quando è disabilitato; Obblighi con il
  riquadro «Prossima scadenza» in mono; a 390 px `overflow: no` su tutte.
- [x] Implementa pagina per pagina (le più piccole prima: 404, Errori, Utenti, Collegamenti, Connettori, poi Contatti,
  Obblighi, Aziende, Impostazioni), un commit per pagina.
- [x] `scripts/e2e.sh companies contacts obligations settings user-settings connectors admin expert devmode` → verde.

### T7.2 Verifica visiva finale
- [x] `screenshot.mjs --out=tmp/audit/design-dopo/finale` (tutte le route, pieno e `--vuoto`): `overflow: no` ovunque,
  nessun testo tagliato senza `title`, altezze ragionevoli (nessuna pagina > 3× la finestra a 1366 se non per elenchi).
- [x] Grep anti-AI (vedi «Strumenti») → 0; `node scripts/design/contrasti.mjs` → tutte «ok»; `grep -rn "shadow-\[" frontend/src` → 0.
- [x] Test unitario nuovo `tests/unit/anti-ai.test.ts` che esegue gli stessi grep sui sorgenti (così la regola resta).
- [x] `docs/design/verifica-rifacimento.md`: per ogni pagina una riga con «prima» (`design-prima/`), tavola del mockup,
  «dopo» (selezione in `docs/design/verifica/`), differenze volute; lista di controllo §7 e §8 con esito.
- [x] `scripts/check.sh` completo → verde. Commit «Rifacimento grafica M7: pagine di servizio e verifica finale».

**Verifica nel browser:** tutte le route a 1366 e 390 (è la verifica finale); confronto con tutte le tavole.
**Rischi:** la verifica finale può scoprire regressioni nelle pagine di M4–M6 (es. dopo i merge della cloud): si
correggono in questa PR se sono piccole, altrimenti in una PR 8 «Correzioni dopo la verifica» (non prevista nel
conteggio); nove pagine in una PR → al massimo due giorni, altrimenti si divide (7a servizio, 7b verifica).

---

## Ordine, conflitti con la sessione cloud, stima

- **Ordine:** M1 → M2 → M3 → M4 → M5 → M6 → M7, ognuna unita prima di iniziare la successiva. M1–M3 non toccano
  le pagine (solo `index.css`, `ui/*`, componenti nuovi e `_layout.tsx`): è lì che si guadagna l'80 % del risultato
  senza conflitti. Le PR di pagina toccano solo JSX e classi dei file di route e di area, mai la logica dei dati.
- **Cloud (`ccr-*`):** oggi la branch `ccr-c386e9c0-gq46gy` è tutta in `main` (PR #106). Nei due giorni passati ha
  toccato di più `preferenze.tsx`, `AppSidebar.tsx`, `profilo.tsx`, `index.tsx`, `candidature.tsx`, `annunci.tsx`,
  `SearchApplySection.tsx`, `SourcesPanel.tsx`: per questo le PR di pagina durano al massimo un giorno, si aprono subito
  dopo `git merge main` e, se un file è caldo quel giorno, la milestone si scambia con la successiva (vincolo globale).
  I file generati (`routeTree.gen.ts`, `client/*.gen.ts`) non si modificano a mano: in caso di conflitto si rigenerano.
- **`main` sempre funzionante:** ogni PR passa `scripts/check.sh` (E2E compresi) prima dell'unione; i nomi di
  variante di `ui/*` non cambiano, così una PR a metà non rompe le pagine non ancora rifatte.
- **Stima:** 7 PR (8 se M5 si divide). Consumo, con 12k di overhead a PR: M1 ≈ 90k, M2 ≈ 130k, M3 ≈ 140k,
  M4 ≈ 120k, M5 ≈ 160k, M6 ≈ 150k, M7 ≈ 160k → **circa 950k token** (0,8–1,1 M) e ~700 chiamate. Le verifiche nel
  browser costano poco se si guardano solo gli screenshot con `overflow` o altezza anomali (regola di
  `docs/ottimizzazione/rifacimento-grafica.md`).
