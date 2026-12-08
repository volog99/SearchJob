# SearchJob vivo: animazioni ed effetti — Specifica

Approvata dal capo l'08/12/2026: fase 1 e fase 2 di seguito, dopo il collaudo.

Data: 08/12/2026. Stato: **bozza corretta dopo tre critici (6,5; 7,5; 7,5) e le scelte del capo dell'08/12, da approvare**. Anteprima approvata (v2): https://claude.ai/artifact/EysKLwYVM2vHen445tWJEL.
Ricerca con le fonti: `docs/riuso/2026-12-08-searchjob-vivo.md`. Grafica: `docs/design/guida-stile.md` (variante F) e
`frontend/src/styles/tokens.css`. Regole: `AGENTS.md`. Quasi tutto frontend; due aggiunte piccole al backend:
`Notizia.festa` con una colonna nuova in `Notification` (fonte delle feste, §3.8, tappa V0b) e `Funnel.fermate` della
dashboard (E6, tappa V4a). Ogni contratto è verificato nel codice: elenco in §12.

## 1. Scopo

Oggi l'app è precisa ma ferma. Il capo la vuole **viva**: animazioni ed effetti belli, ognuno con un motivo.
Ogni effetto deve fare almeno una di queste cose: guidare l'occhio su un cambiamento, mostrare un avanzamento,
premiare un risultato o dare gerarchia. Il lavoro di tutti i giorni resta pulito e veloce; luce e festa solo nei
momenti che contano. Ogni effetto ha tre comportamenti: «piene», «ridotte» e «spente».

## 2. Scelte del capo

| Data | Scelta |
|---|---|
| 07/12/2026 | «Viva, non statica e spenta»; anteprima prima di ogni modifica; ogni effetto con un perché. |
| 07/12/2026 | **Profondità e luce:** inclinazione 3D leggera al passaggio, luce che segue il puntatore, sfondo che respira piano, vetro smerigliato su barre, finestre e avvisi (riferimenti: Apple, Linear, Arc, Stripe). |
| 07/12/2026 | **Dati spettacolari:** grafici che si trasformano, onde dagli annunci nuovi sulla mappa, flussi vivi delle candidature, numeri chiave con profondità. |
| 07/12/2026 | **Personalità:** un segno geometrico di SearchJob che respira, pensa, cerca e festeggia; micro-testi vivi; suoni discreti, spenti di base. |
| 07/12/2026 | **Guida allentata con misura:** bagliori, luci e particelle solo in 4 momenti (risposta positiva, colloquio, prima ricerca del giorno, voto 9–10). |
| 08/12/2026 | Anteprima v2 approvata, link in cima. |
| 08/12/2026 | **A. Dettaglio vero dal backend:** per ogni candidatura il backend dice dove si è fermata (rifiutata, scaduta, senza risposta, ancora in attesa); le perdite non si calcolano per differenza (E6, V4a). |
| 08/12/2026 | **B. Al primo avvio sempre «piene»**, finché il capo non cambia l'impostazione; il sistema non decide il modo di partenza (§3.1). |
| 08/12/2026 | **C. Inclinazione 3D solo con il mouse;** sul telefono nessuna inclinazione (E10). |

## 3. Base comune (tappe V0a e V0b)

### 3.1 Modo del movimento
- `frontend/src/lib/motion.ts`, sul modello di `lib/textSize.ts`: `MotionMode = "piene" | "ridotte" | "spente"`,
  `readMotion(userId)`, `saveMotion(userId, mode)`, `applyMotion(mode)`. Chiave `searchjob:movimento:<utente>` in
  `localStorage`. **Scelta B:** se la chiave manca o non si legge, il modo è **«piene»**, qualunque sia il sistema,
  finché il capo non cambia l'impostazione di partenza (una sola costante, `MOTION_DEFAULT`). Il modo va in
  `document.documentElement.dataset.motion`.
- **Convivenza con `prefers-reduced-motion` (accessibilità, WCAG 2.3.3).** Il sistema non cambia il modo scelto o di
  partenza; resta solo come rispetto minimo: con `reduce` e **senza** una scelta esplicita dell'utente, la prima volta
  compare un avviso discreto, una sola volta («Il tuo sistema chiede meno movimento. Passare a "Ridotte"?», con
  «Sì» e «No, tieni piene»); la risposta si salva come scelta esplicita. Con una scelta esplicita dell'utente decide
  l'interruttore, sempre. Con `reduce` e **nessuna** scelta il modo resta «piene» (scelta B), tranne ciò che sposta lo
  sguardo su tutto lo schermo o simula profondità, i classici disturbi vestibolari. Unica fonte: `motionFlags(mode,
  systemReduce, explicit)` in `lib/motion.ts`, che restituisce `{ particles, aura, tilt, firstRun, waves }`:

  | Effetto | `reduce` e nessuna scelta |
  |---|---|
  | Dissolvenze, ingressi, FLIP delle righe, lancetta, grafici, contatori, micro-testi, segno (E4), scheletri (E14), barra di «Annulla» | come «piene» (scelta B) |
  | Festa (E1, E5): canvas a tutto schermo e particelle | **no**: solo l'alone in dissolvenza, come in «ridotte» |
  | Aura che si muove (E11) | **ferma**; il vetro non cambia |
  | Inclinazione 3D (E10) | **no**; la luce al puntatore resta |
  | Primo avvio (E13) | **non parte**; il segno compare finito |
  | Onde sulla mappa (D1) | **no** |

  Test: unità di `motionFlags` sulle 12 combinazioni (3 modi x sistema `reduce` sì/no x scelta sì/no); un E2E con
  `page.emulateMedia({ reducedMotion: "reduce" })` e la chiave assente: avviso presente, `data-motion="piene"`,
  nessun canvas di festa montato dopo una risposta positiva finta.
- Interruttore «Animazioni: Piene / Ridotte / Spente» in Impostazioni → Generale (`GeneralSection.tsx`, campo in
  `fields/generale.ts`), accanto a «Dimensione del testo». Sotto: «Di partenza: piene». Si può raggiungere anche
  dalla proposta di degrado (3.4) e dalla palette dei comandi.
- **Dove si salvano le impostazioni nuove:** come «Dimensione del testo» (`lib/textSize.ts`: `readTextSize`,
  `saveTextSize`, chiave per utente), nel `localStorage`, per utente e per browser, mai nel backend (sono preferenze
  dello schermo). Chiavi e valori di partenza: `searchjob:movimento:<utente>` = `piene`; `searchjob:annulla:<utente>`
  = `10` (`5` | `10` | `30` | `sempre`, E12); `searchjob:suoni:<utente>` assente = spenti (`si` = accesi, D2);
  `searchjob:sfondo:<utente>` assente = in movimento (`fermo` = «Ferma lo sfondo», 3.4). Valore assente, vuoto, sconosciuto
  o `localStorage` che lancia → valore di partenza, nessun errore (regola: nessun campo obbligatorio). Test di unità per
  ogni chiave con valore vuoto, valore non valido e archivio che lancia.
- La regola globale di `index.css` per `prefers-reduced-motion` diventa `html[data-motion=spente]` (tutto a 0,01 ms)
  più `html[data-motion=ridotte]` (vedi 3.3).
- **Animatori fuori da `animate()`** (devono seguire i modi): (1) keyframe di `index.css` e `tw-animate-css`
  (shadcn): in «ridotte» le classi `animate-*`/`data-[state]` che **muovono** (slide, zoom) sono neutralizzate da una
  regola che azzera `transform` e lascia l'opacità; in «spente» `animation-duration: .01ms`. **Eccezione esplicita per
  gli indicatori di avanzamento e di attività** (`animate-spin`, `animate-pulse` degli scheletri, `shimmer`,
  `pulse-dot`, barre indeterminate, `GlobalProgress`), riconosciuti dall'attributo `data-busy` (componente
  `Common/Busy.tsx`, che sostituisce i 10 usi attuali di `animate-spin`): in «piene» restano come oggi; in «ridotte»
  restano ma più lenti (ritmo ×2) e senza spostamento oltre la rotazione; in «spente» sono **statici ma visibili**,
  con il testo «In corso…» accanto o al posto dell'icona (uno scheletro resta un riquadro grigio fermo). Così
  l'avanzamento non sparisce mai. Test: E2E nei tre modi su uno spinner e su `GlobalProgress` (visibili, con
  «In corso…» in «spente»); (2) Leaflet: `zoomAnimation`, `fadeAnimation`, `markerZoomAnimation` e l'animazione
  di `flyTo` si impostano a `motion !== "piene"` alla creazione della mappa e si riapplicano al cambio di modo
  (`map.options.*` più `setView` senza `animate`); `markercluster`: `animate: false` fuori da «piene»;
  (3) `lib/pageTransition.ts`: nessuna View Transition fuori da «piene», con rilevamento della funzione e cambio
  secco dove non c'è (Firefox); (4) `useCountUp` (`Common/CountUp.tsx`, oggi legge `matchMedia` alla riga 20) e ogni
  `requestAnimationFrame` leggono il modo; (5) **gli altri due lettori diretti del sistema**, trovati con
  `grep -rn "prefers-reduced-motion" frontend/src`: `components/Collaudo/tema.css` (blocco `@media
  (prefers-reduced-motion: reduce)` alla riga 984, che toglie le `transition` in `.collaudo *`) perde il blocco,
  perché la regola globale su `html[data-motion]` copre già `.collaudo`; `components/Profile/DocumentReading.tsx`
  (`useReducedMotion()` con `matchMedia`, righe 17–29) usa `useMotion() !== "piene"` da `lib/motion.ts`: fuori da
  «piene» le parole e i dati letti compaiono tutti subito, come oggi con `reduce`.
  **Test del CSS** (unità, solo testo: `movimento-css.test.ts`): legge con `node:fs` `src/index.css`,
  `src/styles/*.css` e `src/components/Collaudo/tema.css`; fallisce se (a) un `@keyframes` non è classificato in
  `lib/motionCatalog.ts` (`MOTION_CATALOG: Record<string, "busy" | "fade" | "move">`; oggi i 10 di `index.css`:
  `fade-in`, `rise`, `list-in`, `bar-fill`, `check-pop`, `shimmer`, `global-bar`, `pulse-dot`, `drawer`,
  `indeterminate`), (b) un nome «move» non ha la sua regola sotto `html[data-motion=ridotte]`, (c) la stringa
  `prefers-reduced-motion` compare in `src/` (CSS o TS, `vendor/` e `client/` esclusi) fuori da `lib/motion.ts`. Un
  E2E per modo apre la mappa e il dialogo e verifica `getAnimations()`.

### 3.2 Un solo punto d'ingresso
`frontend/src/lib/animate.ts`, l'unica strada per le animazioni da script:
- `animate(el, keyframes, options?, reduced?: Keyframe[] | "fade" | null): Animation | null`. Con «spente» non
  anima. Con «ridotte» usa `reduced`: dissolvenza di 160 ms per `"fade"`, nessuna animazione per `null`.
  **Lo stato finale è sempre quello naturale dell'elemento**: l'animazione parte da prima (`fill: "backwards"`).
- `flip(elements, mutate, options, main?)`: misura, cambia il DOM e anima la differenza solo con `transform`.
- `spring`: la molla come `linear(...)` calcolata (ζ 0,6, circa 550 ms); senza supporto, `cubic-bezier(.34,1.3,.64,1)`.
- `useCountUp` (già in `Common/CountUp.tsx`) legge il modo da qui; correzione: avanzamento mai negativo
  (`Math.max(0, …)`), perché il tempo di `requestAnimationFrame` può precedere l'avvio.
- **Mai aspettare `animation.finished`** per cambiare lo stato: in una scheda nascosta le animazioni si fermano e la
  promessa non arriva. Si usa un `setTimeout` della stessa durata.

### 3.3 Token in `tokens.css`
Restano `--ease`, `--d-fast` 160, `--d-mid` 200, `--d-slow` 240. Si aggiungono:
`--d-enter` 280 (ingressi e cambi di vista), `--d-data` 640 (grafici che si trasformano), `--d-reward` 1000
(festa), `--d-ambient` 28 s (sfondo), `--ease-out` `cubic-bezier(.3,0,0,1)`, `--ease-pop` `cubic-bezier(.34,1.35,.64,1)`
(lancetta, puntine), `--glow-ok` e `--glow-acc` (gradienti radiali del premio, derivati da `--ok` e `--acc`).

### 3.4 Prestazioni
- Si animano solo `transform` e `opacity`. Eccezioni con nome: Canvas 2D (particelle, onde, flussi),
  `stroke-dashoffset` di una sola linea nel grafico, il disegno dei flussi durante 700 ms.
- Un solo `requestAnimationFrame` per canvas, fermo quando non c'è niente da disegnare o il canvas non è in vista
  (`IntersectionObserver`) o la scheda è nascosta (`document.hidden`).
- **Vetro e aura (una sola via, senza cambi automatici).** L'aura è fatta di tre macchie già morbide (gradienti
  radiali larghi) su un livello `isolation: isolate` a sé: `backdrop-filter` non attraversa mai un contenuto in
  moto. Quindi: (a) **barra in alto, barra laterale e avvisi hanno vetro «finto»**: colore della superficie opaco al
  **92 %**, bordo di luce e rumore statico (immagine in CSS), senza `backdrop-filter`; costa zero a ogni fotogramma;
  (b) **dialoghi e pannelli a comparsa hanno vetro vero** (`backdrop-filter: blur`), perché sotto un dialogo c'è lo
  scrim e l'aura è messa in pausa mentre è aperto (sotto non c'è moto); (c) l'aspetto del vetro **non cambia mai da
  solo** (né dopo 60 s, né in base al modo): cambia solo la pausa dell'aura. Con `pointer: coarse` sotto 900 px il
  vetro vero dei dialoghi diventa pieno al 92 %.
  **Differenza accettata tra vetro finto e vero.** Sotto la barra in alto scorre contenuto vero, non solo l'aura. Con il
  vetro finto al 92 % il testo che passa sotto si vede come un'ombra **nitida ma illeggibile**: calcolato sui colori
  della guida (testo `--tx` #EFF0F3 sotto una barra `--s1` #191A1D), il contrasto tra «testo sotto» e «fondo sotto» è
  circa **1,2:1**; con il vetro vero lo stesso testo sarebbe sfocato. Si accetta questa differenza (barra di 48 px, si
  vede solo mentre si scorre) in cambio del costo zero. Prova in V6a: schermata della CI a 1280 px con l'elenco degli
  annunci scorso sotto la barra, allegata alla PR; criterio: contrasto ≤ 1,3:1 misurato sui pixel della barra.
  Il costo del blur dei dialoghi si misura **in CI** (§3.4, job delle misure, dialogo aperto sopra l'aura); se supera la
  soglia, anche i dialoghi passano al vetro finto.
- **Aura in pausa** (cambia solo il moto, mai l'aspetto del vetro): si ferma con `visibilitychange` (scheda nascosta),
  con `window blur` (finestra senza fuoco), dopo **60 s senza input** (puntatore, tasti, tocco), mentre è aperto un
  dialogo e con `navigator.connection.saveData`. Riparte al primo input con una dissolvenza di 400 ms. Limiti noti:
  `getBattery()` esiste solo in Chromium e `saveData` quasi solo su Android, quindi su Firefox e Safari la protezione
  energetica è solo `visibilitychange` e inattività; nessun controllo del risparmio batteria. Per WCAG 2.2.2
  (movimento oltre 5 s) il controllo «Animazioni» è raggiungibile anche dalla palette dei comandi e dal pulsante
  «Ferma lo sfondo» nel menu del segno, non solo da Impostazioni.
- Niente animazioni su `filter` o su elementi con `mix-blend-mode`. Massimo 12 elementi in animazione insieme
  nelle liste (gli altri entrano senza movimento).
- Le durate oltre 400 ms solo per premi, grafici e sfondo.
- **Misure solo in CI, mai sul PC** (AGENTS.md: il PC resta libero; niente suite né E2E in locale). Le fa un workflow
  a sé, `.github/workflows/vivo-misure.yml` (V0b), su `pull_request` che tocca `frontend/**`, su `push` a `main` e a mano
  (`workflow_dispatch`); solo `ubuntu-latest`, un giro. Riusa `scripts/e2e.sh` (valori finti, build di produzione,
  backend nuovo; passa gli argomenti a `playwright test`, riga 64) con lo spec `tests/vivo-misure.spec.ts`, escluso
  dagli E2E normali con il tag `@misure` (`grepInvert: /@misure/` in `playwright.config.ts`, tolto quando
  `VIVO_MISURE=1`). Misura: per ogni effetto, 3 s di `requestAnimationFrame` (intervalli tra
  fotogrammi, p95) più la pagina ferma come riferimento; poi il JS iniziale (gzip dei file JS che `index.html` carica
  all'avvio) e i moduli pigri. Scrive i numeri nel riepilogo del job e in un commento della PR; l'artefatto JSON resta
  30 giorni. Tempo previsto: 6–8 min, in parallelo agli E2E (che oggi durano 16–24 min per parte con 3 giri: esecuzione
  47951403371 su `main`, 08/12/2026), quindi la durata totale della CI non cresce.
- **Obiettivo e soglia verificata.** L'obiettivo di progetto sono **60 fps sui PC veri**. La CI non ha GPU, quindi lì non si
  può verificare: la soglia verificata in CI è una sola, sotto. I 60 fps veri li conferma la prova del capo al collaudo
  degli effetti (voce 6 sotto).
- **Una sola soglia: p95 dell'intervallo tra fotogrammi ≤ 25 ms (almeno 40 fps al 95° percentile), sul runner
  `ubuntu-latest` senza rallentamento della CPU.** Perché 25 e non 16,7: il runner GitHub ha 4 vCPU condivise e nessuna
  GPU, quindi Chromium disegna in software; anche una pagina ferma a 60 Hz ha un p95 sopra 16,7 ms per il tremolio del
  timer, e 16,7 darebbe un avviso sempre rosso, cioè inutile. A 25 ms la soglia vede ancora i difetti veri: un
  `backdrop-filter` sopra contenuto in moto o un ciclo di canvas che costa più di un fotogramma, che in disegno
  software superano 30–50 ms. Niente rallentamento 4x: sul runner condiviso moltiplica il rumore. **Validità:** se la
  pagina ferma ha p95 > 20 ms il giro è «non valido» (runner sovraccarico) e non conta.
- **All'inizio è solo un avviso:** il job finisce **sempre verde** (l'esito sta nel testo del riepilogo), perché
  `scripts/controlli_pr.py::_mergeable` non unisce con un solo controllo rosso. **Diventa bloccante nella PR di V6b**
  (il job esce rosso sopra soglia) solo se le ultime 10 esecuzioni valide su `main` hanno tutte ogni effetto ≤ 25 ms;
  il conteggio si scrive nella PR di V6b. Altrimenti resta avviso e lo si scrive nella roadmap con il numero misurato.
- **La sola prova su un PC vero è quella del capo, al collaudo degli effetti** (dopo V6b): sei voci nuove in
  `docs/collaudo/voci.json` (gruppo «Movimento», aggiunte da V6b), ognuna con passi e atteso:
  1. sulla Board, una scheda portata a «Colloquio»: festa fluida, senza scatti, e la scheda al suo posto alla fine;
  2. in Annunci, con l'aura accesa, scorrere un elenco lungo e aprire un dialogo: scorrimento fluido, il dialogo si
     apre senza ritardo;
  3. con il mouse sui Totali della dashboard: inclinazione e luce seguono il puntatore senza ritardo, testo nitido;
  4. dashboard ferma per 2 minuti con i flussi in vista: ventole tranquille, CPU del browser sotto il 15 % in Gestione
     attività dopo i 60 s senza input (aura in pausa);
  5. Impostazioni → Animazioni: «Ridotte» e poi «Spente» calmano tutto subito; in «Spente» gli indicatori mostrano
     «In corso…»;
  6. fluidità: sulla Board, in Annunci e sulla dashboard con gli effetti in «Piene», niente scatti visibili e, se il
     browser lo mostra (Chrome: Strumenti per sviluppatori, Prestazioni, contatore FPS), 60 fps durante la festa, lo
     scorrimento e l'inclinazione. È la conferma dell'obiettivo di 60 fps, che la CI non può dare.
- **Degrado automatico (proposta, mai un cambio da solo; coerente con la scelta B del capo):** `lib/motionGuard.ts`
  (caricato con `import()`) osserva i fotogrammi **solo mentre un effetto è attivo** (non il carico normale di React o
  della mappa). Se 3 finestre di 60 fotogrammi hanno p95 > 33 ms, in **almeno 2 sessioni diverse** e **mai alla prima
  sessione** (mai al primo avvio), compare un avviso discreto «L'app è lenta su questo computer. Passare a "Ridotte"?
  [Sì] [No, tieni piene]»; il modo non cambia finché l'utente non risponde «Sì». «No» non richiede per 30 giorni. È
  una proposta, non una deroga: l'impostazione dell'utente (e il default «piene») non si tocca mai da sola. Test di
  unità con il cronometro finto (nessun cambio senza risposta; nessun avviso alla prima sessione).
- **Budget di JS per gli effetti:** in V0b si **misura il JS iniziale di partenza** nel job delle misure in CI (sopra; non
  con `scripts/misure.sh`, che legge il `.env` vero e gira sul PC) e lo si scrive nella PR; il budget si fissa lì, sulla
  misura, e non a priori. Si prevede: nucleo iniziale (`motion`, `animate`,
  `activity`, `Logo` animato) circa 6 KB gzip; tutto il resto con `import()`: `celebrate` e il suo canvas, `FlowChart`,
  `Trend` animato, `Aura`, `FirstRun`, `motionGuard`, `sound`, `useTilt`. Soglie: crescita del JS iniziale ≤ la
  misura del nucleo più 2 KB di margine; ogni modulo pigro ≤ 20 KB gzip. Nessuna dipendenza nuova.

### 3.5 Contratto minimo di ogni canvas
Checklist in V0a (`lib/canvasLayer.ts`, con test di unità): `devicePixelRatio` (tetto 2) e ridimensionamento con
`ResizeObserver`; `aria-hidden="true"`, `pointer-events: none`; z-index dai token (`--z-aura` 0, `--z-map-wave` 450,
`--z-celebrate` 9000, sotto i dialoghi); contesto 2D nullo (si salta in silenzio); un solo
`requestAnimationFrame`; pulizia allo smontaggio. Le onde su Leaflet stanno in un pannello della mappa
(`map.createPane`) e non intercettano i clic.

### 3.6 Feste: coda, deduplicazione e limite
`lib/celebrate.ts` ha una **coda con un solo premio per volta**. Contratto:
`celebrate(ev: { id: string; kind: "ok" | "acc"; origin?: DOMRect | { x: number; y: number } }): void`.
- ogni festa ha un `id` (`notizia:<id>` per la fonte globale di §3.8, `stato:<candidatura>:<stato>` per uno
  spostamento a mano, `ricerca:<giorno>` per la prima ricerca) memorizzato in `localStorage` (ultimi 200): lo stesso
  evento **non si festeggia due volte**, nemmeno dopo un ricaricamento o una sincronizzazione;
- **più schede aperte:** prima di festeggiare la scheda prende il lucchetto `navigator.locks.request("searchjob-feste")`
  (Web Locks, in Chromium, Firefox e Safari dal 15.4), rilegge l'elenco, scrive l'`id` e solo dopo festeggia: la
  seconda scheda trova l'`id` già scritto e lo salta. Senza `navigator.locks` si scrive e si rilegge subito dopo
  (rischio residuo: due feste in due schede nello stesso istante; accettato);
- parte **solo a scheda visibile e con finestra attiva**; un evento arrivato in background resta in coda e si
  festeggia al ritorno, ma al massimo uno (gli altri diventano una riga «Altre 2 risposte positive» nell'avviso);
- distanza minima di **10 s** tra due feste e **al massimo 5 al giorno**; più voti 9–10 nella stessa ricerca danno
  **un solo alone** (quello del voto più alto), non uno per annuncio;
- niente festa con `saveData` e quando il modo non è «piene».
Test di unità: deduplicazione, coda, tetto giornaliero, scheda nascosta (cronometro e `document.hidden` finti).

### 3.7 Segno bloccato: timeout
`setActivity(state, source)` restituisce un `release()`; ogni fonte lo chiama a fine lavoro, **anche in errore e in
annullamento** (`try/finally` nei punti d'uso). In più ogni stato non `idle` ha un **timeout di guardia**: `think`
90 s, `search` 5 min, `party` 1,6 s; allo scadere il segno torna a `idle` da solo e registra un avviso nel log del
frontend. Test di unità: fonte che non rilascia, fonte che lancia, due fonti di cui una si blocca.

### 3.8 Fonte globale delle feste (tappa V0b)
Le feste di E5 nascono in due modi, entrambi verificati nel codice (§12).

**(a) Risposte lette dalla posta: le notifiche (T5).** Il flusso globale c'è già: la query `[K.notices, id]`
(`DashboardService.readAvvisi`, `refetchInterval: 60000`) in `components/Notices/NoticesButton.tsx`, montato in
`routes/_layout.tsx` su ogni pagina, restituisce `AvvisiOut.notizie: Notizia[]` (`backend/searchjob/dashboard/avvisi.py`).
Il tipo della notifica **non basta**: `kind == "colloquio"` lo usano sia la risposta dell'azienda
(`mail/replies.py::_apply`) sia il promemoria del giorno prima (`notifications/reminders.py::interview_reminders`), e
`kind == "risposta"` comprende i rifiuti. Contratto piccolo, esplicito:
- `notifications/models.py::Notification` guadagna `festa: str | None = Field(default=None, max_length=12)`, valori
  `"colloquio"` | `"positiva"`; migrazione alembic `0131_notifica_festa.py` (prossimo numero libero dopo `0130_indagine_online.py`), creata con
  `scripts/mig.sh`: aggiunge la colonna annullabile `festa` a `notification`, nessun dato da spostare, `downgrade` che la
  toglie; test di upgrade e downgrade (la colonna compare e sparisce, le righe esistenti restano con `festa` nulla);
- `notifications/service.py::notify(..., *, to_system=True, festa: str | None = None)` la salva; il doppione delle
  24 ore (`DEDUP`) restituisce la notifica esistente com'è;
- `mail/replies.py::_apply` passa `festa="colloquio"` per la categoria `colloquio` (notifica `colloquio`) e
  `festa="positiva"` per `documenti` (notifica `serve_intervento`): sono le due risposte che `insights/metrics.py::outcome`
  conta come positive (`risposta_colloquio`, `risposta_documenti`). Rifiuti, «altro», conferme e promemoria restano
  senza festa;
- `dashboard/avvisi.py::Notizia` guadagna `festa: str | None = None`, riempito in `_news`; client rigenerato con
  `scripts/client.sh` (`frontend/src/client/types.gen.ts`, tipo `Notizia`).
- Frontend: V0b sposta le opzioni della query in `components/Notices/noticesQuery.ts` (`noticesQuery(id)`), usate da
  `NoticesButton.tsx` e dal nuovo `Common/CelebrationFeed.tsx` (in `VivoLayers`): stessa chiave, quindi una sola
  richiesta condivisa da react-query, nessun interrogatorio in più. Una notizia fa partire la festa se `festa` non è
  nulla, non è letta, è nata da meno di 24 ore e `notizia:<id>` non è nell'elenco delle feste fatte (§3.6). Al primo
  caricamento della pagina al massimo una, la più recente; le altre diventano la riga «Altre N risposte positive».
  Ritardo massimo: 60 s (l'intervallo della query), accettato: anche la posta si legge a intervalli.
- Origine: la scheda `[data-app-id=<id>]` (attributo nuovo, V3, su `<article data-testid="scheda-candidatura">` di
  `Board.tsx`) se la Board è in vista (l'id viene dal `link` `/candidature?app=<id>`, letto
  con `Notices/links.ts::splitLink`); altrimenti il segno nella barra laterale.

**(b) Spostamento a mano verso «Colloquio» o «Offerta» (tappa V3).** `api/routes/applications.py::set_status` non crea
notifiche (solo l'evento `stato_manuale`), quindi la festa nasce nel frontend: in `Applications/Board.tsx` (mutazione
`move`) e in `Applications/ApplicationDetail.tsx` (mutazione `status`), in `onSuccess`, se il nuovo stato è `colloquio`
o `offerta` ed è **più avanti** del precedente nell'ordine `inviata < risposta < colloquio < offerta` (lo stesso di
`mail/replies.py::_RANK`; da `rifiutata` o `ritirata` conta come in avanti): `celebrate({ id: "stato:<candidatura>:<stato>", kind: "ok",
origin: <rettangolo della scheda> })`. Mai in `onMutate`: un errore non deve festeggiare.

**Scartati, con il perché:** `Applications/useAppEvents.ts` è la query degli eventi di **una** candidatura
(`[K.events, appId]`), non un flusso globale; `lib/sse.ts` legge solo lo stream della chat dell'assistente (POST),
usato solo da `Assistant/ChatPanel.tsx`; `hooks/useLiveStream.ts` è l'SSE di Monitor, Collaudo e eventi di una ricerca
(`useMonitorStream`, `useCollaudoStream`, `NewSearch/SearchEvents.tsx`), attivo solo su quelle pagine.

Test: backend (V0b) risposta `colloquio` → `festa == "colloquio"`; `documenti` → `"positiva"`; `rifiuto`, `altro` e
promemoria del colloquio → `None`; evento spento in Impostazioni → nessuna notifica; doppione nelle 24 ore → la prima.
Unità (V0b, `movimento-feste.test.ts`): primo caricamento con notizie lette o vecchie → nessuna festa; una nuova tra
due letture → una festa; stessa notizia dopo un ricaricamento → nessuna; tre nuove insieme → una festa più la riga
riassuntiva. E2E (V3): `page.route("**/profiles/*/avvisi")` (rotta in `dashboard/api.py`) aggiunge una notizia con `festa: "colloquio"` → in
«piene» il canvas di festa si monta una volta; in «spente» nessun canvas.

## 4. Gli effetti

Formato per ogni effetto: dove va, contratto, durata, «ridotte» / «spente», test. «E2E spento» = il test funzionale
normale: tutti gli E2E partono già in «spente», perché `tests/auth.setup.ts` scrive la chiave
`searchjob:movimento:<utente>` = `spente` nel `localStorage` prima di salvare `playwright/.auth/user.json`, lo
`storageState` del progetto `chromium` (`playwright.config.ts`); verifica lo stato finale. «E2E piene» = la pagina
aperta con `withMotion(page, "piene")` (`tests/utils/motion.ts`: `page.addInitScript` che riscrive la chiave prima del
caricamento), fa partire l'effetto e verifica con `element.getAnimations()` il nome o la durata attesi, **senza
aspettarne la fine**. «E2E ridotte» = un giro per pagina, non per effetto (§10). Ogni PR di effetto riempie la casella del
**test di motivo**: l'effetto fa almeno una di queste cose, quale? (cambiamento, avanzamento, premio, gerarchia).

### 4.1 Subito

**E1. Ricerca viva con il segno che cerca** (5 h, rischio basso). Le fonti si accendono mentre vengono lette (barra
sottile color sabbia), il contatore «raccolti» sale, gli annunci entrano al loro posto per voto, il micro-testo
racconta («LinkedIn: 12 letti, 2 adatti»). Alla **prima ricerca finita del giorno** (giorno locale) una festa breve
dal pulsante «Cerca ora» e l'avviso «Prima ricerca di oggi: 6 annunci nuovi». **Condizione: la ricerca finisce senza
errori, non è annullata e ha almeno 1 annuncio pertinente.** Con 0 risultati, con un errore o annullata: **nessuna
festa** e nessun avviso di premio (solo il riepilogo normale). Perché: avanzamento; il premio solo una volta al giorno
resta un premio. Il momento è tra i 4 voluti dal capo; se in uso risulta rumoroso si riduce a solo avviso (decisione
del capo).
- Dove: `Jobs/SearchStatus.tsx`, `Jobs/SearchDetails.tsx`, `Jobs/useSearchRun.ts`.
- Contratto: `useSearchRun` espone già lo stato; si aggiunge `onFinished(summary: {collected, pertinent, best})`.
  La festa la decide `lib/celebrate.ts`: `firstOfDay(key: "ricerca"): boolean` (data in `localStorage`).
  Il segno riceve lo stato con `setActivity("search" | "idle")` (3.7).
- Durate: barra di fonte pari alla lettura reale; contatore 500 ms; festa 1000 ms.
- Ridotte: fonti e numeri cambiano senza movimento, niente particelle, alone in dissolvenza. Spente: niente festa.
- Gli annunci in arrivo durante la ricerca si **raggruppano ogni ~400 ms** (un solo FLIP per gruppo). Se il puntatore è
  sull'elenco o il fuoco è dentro una riga, **l'elenco non si muove**: compare il pulsante «N nuovi annunci» e al clic
  l'elenco si riordina per voto (con il FLIP). Così l'ordine mostrato è sempre quello per voto o quello congelato in
  attesa del clic. Verificato nel codice (08/12/2026): l'elenco di `Jobs/` non è virtualizzato.
- Test: unità `firstOfDay` (stesso giorno, giorno dopo, archivio che lancia) e il raggruppamento; E2E spento: fine
  ricerca con provider finto → contatori finali, avviso presente una sola volta nello stesso giorno; E2E piene: la barra
  di una fonte ha un'animazione `transform` con la durata attesa; E2E ridotte: solo `opacity`.

**E2. Le righe si fanno posto** (3 h, medio). Un annuncio nuovo entra nella sua posizione: le righe sotto scivolano
(FLIP), quella nuova si schiarisce un attimo con «nuovo». Perché: guida l'occhio sul cambiamento.
- Dove: elenco di `Jobs/JobsView.tsx` e `JobRow.tsx`. Contratto: `flip()` di 3.2; `JobRow` prop `isNew?: boolean`.
- Durata 260 ms; massimo 12 righe animate. Ridotte: solo dissolvenza della nuova. Spente: niente.
- Rischio: liste virtualizzate o ordinamento che cambia sotto il dito; il FLIP si salta se l'utente sta scorrendo, se il
  puntatore è sull'elenco o il fuoco è in una riga; gli arrivi in streaming si raggruppano (vedi E1).
- Test: unità `flip` con elementi finti (calcolo dello spostamento); E2E spento: riga nuova al posto giusto; E2E piene:
  `getAnimations()` sulle righe sotto la nuova ha `transform` e durata 260 ms; E2E ridotte: solo `opacity`.

**E3. Voto 9–10 che si illumina** (2 h, basso). Al primo ingresso tacche accese una a una e lancetta che ruota fino
al voto. Solo per 9 e 10 una luce calda dietro il quadrante; il 10 chiude con il doppio anello e poche scintille.
Perché: gerarchia; da 8 in giù nessuna luce, così la luce è un segnale.
- Dove: `Vote/Quadrant.tsx` (prop `animate?: "enter" | false`, `glow?: boolean` calcolato da `vote >= 9`).
  Nell'elenco solo sulle righe nuove; nel dettaglio sempre al primo ingresso.
- Durate: lancetta 520 ms `--ease-pop`, tacche 42 ms l'una, alone 800 ms. Ridotte: alone fisso senza movimento.
  Spente: quadrante finale, alone fisso per 9–10.
- Test: unità `glow` per 8/9/10 e voto vuoto; E2E spento: quadrante con `data-glow` solo su 9–10; E2E piene: la lancetta
  ha un'animazione `transform` di 520 ms; E2E ridotte: solo `opacity`.

**E4. Il segno di SearchJob** (3 h, basso). Segno geometrico, metà lente e metà quadrante (10 tacche, nucleo, punto
arancio). Stati: `idle` respira (4,8 s), `think` tre punti che girano (AI al lavoro), `search` una luce che lo
scorre come un radar, `party` raggi verdi e alone (1,6 s, poi `idle`). Perché: personalità e stato dell'app con la
coda dell'occhio. Mai una mascotte.
- Dove: `Common/Logo.tsx` (variante `icon` diventa il segno animato), barra laterale, avvisi di festa.
- Contratto: `lib/activity.ts` con `setActivity(state, source): release()` e `useActivity()`, con timeout di guardia (3.7); `think` lo impostano
  `GlobalProgress` e le attività AI, `search` la ricerca, `party` `celebrate()`. Più fonti insieme: vince
  `party` > `search` > `think` > `idle`.
- Ridotte e spente: niente movimento; lo stato si vede ancora (punti fermi, luce ferma, raggi fermi per 1,6 s).
- Test: unità della priorità degli stati e dei timeout (3.7); E2E spento: `data-st` sul segno durante una ricerca
  finta; E2E piene: il segno `idle` ha un'animazione di 4,8 s; E2E ridotte: nessuna animazione, `data-st` corretto.

**E5. Il colloquio arriva: festa con luce** (3 h, basso). **Trigger (§3.8):** (a) una notizia con `festa` =
`"colloquio"` o `"positiva"` dalla query globale degli avvisi, cioè una risposta `risposta_colloquio` o
`risposta_documenti` letta dalla posta (le due che `insights/metrics.py::outcome` conta come positive); (b) uno
spostamento a mano riuscito verso `colloquio` o `offerta` sulla Board o nel dettaglio. **Solo eventi nuovi:** al
caricamento non si festeggia ciò che è già letto, più vecchio di 24 ore o già festeggiato (§3.6, §3.8). **Origine:** il
rettangolo della scheda se la Board è visibile; altrimenti (altra pagina) il segno nella barra laterale; il volo
`flip` solo con la Board aperta. La festa vale in tutta l'app, perché la query degli avvisi gira su ogni pagina (§3.8),
nei limiti di `motionFlags` (§3.1). Con errore della mutazione o notizia senza `festa`: nessuna festa.
Quando succede: spunta che si gonfia, alone verde, frammenti geometrici che saltano e ricadono, data del
colloquio che sale; il segno festeggia. Perché: premia il risultato più importante.
- Dove: `Applications/Board.tsx`, `ApplicationDetail.tsx` (la fonte globale `Common/CelebrationFeed.tsx` è di V0b).
  La scheda vola nella colonna nuova con la molla (`flip` + `spring`), le altre si ricompattano.
- Contratto: `lib/celebrate.ts`: `celebrate({ id, kind, origin? })` (§3.6), un canvas unico a tutto schermo
  (`Common/CelebrationLayer.tsx` in `Common/VivoLayers.tsx`, contratto 3.5), 70 particelle al massimo, si ferma da solo;
  coda e deduplicazione come in 3.6.
- Durate: molla circa 550 ms, festa 1000 ms. Ridotte: alone in dissolvenza, niente particelle né molla.
  Spente: niente.
- Test: unità `celebrate` con contesto 2D finto iniettato (nessuna particella con «ridotte» e «spente»; coda,
  deduplicazione, tetto); unità della regola di (b) (nessuna festa in `onError` né all'indietro, da `offerta` a `colloquio`; sì da `colloquio` a `offerta`);
  E2E spento: scheda nella colonna «Colloquio» e testo della data; E2E piene: la scheda ha un'animazione `transform` di
  circa 550 ms e il canvas di festa è montato; ridotte nel giro per pagina (§10); fps nel job delle misure (3.4).

**E6. Flussi vivi delle candidature** (22 h in tre tappe, con il backend, medio). L'imbuto diventa un diagramma a
flussi: inviate → risposte → colloqui → offerte, con le perdite in grigio, **ognuna con il suo vero motivo**. Puntini
scorrono lungo le bande in proporzione ai numeri, solo mentre il grafico è in vista; una risposta positiva manda
un'ondata verde e le bande si allargano in 700 ms. Perché: progresso e punti di perdita leggibili prima delle cifre.
- **Quale imbuto.** `Dashboard/Funnel.tsx` riceve `data.funnel` da `DashboardView.tsx` (riga 225), cioè il tipo
  `Funnel` di `backend/searchjob/dashboard/service.py` (riga 65: `inviate`, `risposte`, `colloqui`, `offerte`),
  calcolato in `dashboard()` (riga ~293) con `outcome()` su ogni candidatura. **Non** è `InsightFunnel` di
  `api/routes/insights.py`, che `Insights/InsightsView.tsx` (righe 129–133) mostra solo come cinque numeri: il
  contratto nuovo va sul `Funnel` della dashboard; la pagina Insight resta com'è.
- **Dato vero (scelta A, V4a, 7 h).** Il backend dice per ogni candidatura inviata dove si è fermata. Stati veri
  (verificati il 08/12/2026): `StatusIn` di `api/routes/applications.py` ammette a mano `inviata`, `risposta`,
  `colloquio`, `offerta`, `rifiutata`, `ritirata`; la posta mette anche `serve_intervento` (`mail/replies.py::_apply`,
  categoria `documenti`). Eventi `ApplicationEvent.kind` `risposta_<categoria>` (`colloquio`, `rifiuto`, `documenti`,
  `altro`; `risposta_conferma` escluso da `outcome()`); `Application.interview_at`, `status_manual`, `sent_at`.
- **Un solo passaggio sugli eventi.** Oggi `outcome(session, app, now)` (`insights/metrics.py`, riga 52) fa una query
  degli eventi per candidatura (N+1). V4a la divide senza cambiarne il comportamento: `_outcome(app, events, now) ->
  Outcome` pura; `outcome()` resta con la stessa firma per gli altri quattro chiamanti (`insights/experiments.py`,
  `insights/proposals.py`, `group_rates` in `metrics.py`, `api/routes/insights.py`). Nuova, nello stesso file:
  `outcomes_with_stops(session, apps, now, jobs_data: Mapping[uuid.UUID, dict]) -> list[tuple[Outcome, Stop | None]]`,
  che carica gli eventi di **tutte** le candidature con **una** query (`ApplicationEvent.application_id IN (…)`) e
  calcola `Outcome` e `Stop` sugli stessi eventi. `dashboard()` la usa al posto della lista di `outcome()` e le passa
  `{job.id: job.data or {} for job, _ in jobs}`: gli annunci sono già caricati da `_jobs()` con una query, quindi
  nessuna query in più. Test: con 5 candidature la chiamata della dashboard esegue **una sola** SELECT su
  `application_event` (contatore `event.listen(engine, "before_cursor_execute", …)`, come in
  `backend/tests/core/test_velocita_t4.py`).
- **Scadenza dell'annuncio.** `expires_at` è una stringa in `Job.data` (campo `JobPosting.expires_at: str | None`,
  `jobs/models.py` riga 30), non un `datetime`. Si interpreta come fanno già `jobs/deadlines.py::_day` e
  `applications/calendar_feed.py::_day`: i primi 10 caratteri in ISO (`date.fromisoformat(str(v)[:10])`), un **giorno
  di calendario italiano** senza ora; illeggibile o assente → si ignora. Nuova funzione privata `_expiry_day(data) ->
  date | None` in `metrics.py` con la stessa regola (non si importa `_day` privato di un altro modulo).
  **«Scaduta» contro «senza risposta».** `expires_at` è il termine per candidarsi: dopo, l'azienda di solito seleziona
  ancora, quindi un annuncio scaduto **dopo** l'invio non spiega il silenzio. `scaduta` vale solo se la candidatura è
  partita **dopo** la chiusura: `_expiry_day(...) < clock.local_date(app.sent_at)` (l'ultimo giorno è ancora aperto).
  Negli altri casi senza risposta decidono le righe 7 e 8.
- Contratto: `dashboard/service.py::Funnel` guadagna `fermate: list[Stop] = []`, con
  `Stop { fase: "inviata" | "risposta" | "colloquio"; esito: "rifiutata" | "ritirata" | "scaduta" | "senza_risposta" |
  "in_attesa"; n: int }` (modello Pydantic in `insights/metrics.py`). **Esito**, tabella di decisione (si applica la
  prima riga che combacia; ogni riga ha un test):

  | # | Condizione | Esito | Fase |
  |---|---|---|---|
  | 1 | `status == "offerta"` | nessuna fermata (è nelle `offerte`, stesso predicato del funnel di oggi) | — |
  | 2 | `status == "ritirata"` | `ritirata` | la più alta nella storia |
  | 3 | `status == "rifiutata"`, oppure (non manuale) evento `risposta_rifiuto` | `rifiutata` | la più alta nella storia, almeno `risposta` |
  | 4 | `outcome.interview` | `in_attesa` | `colloquio` |
  | 5 | `outcome.replied` | `in_attesa` | `risposta` |
  | 6 | nessuna risposta e `_expiry_day(job) < local_date(sent_at)` | `scaduta` | `inviata` |
  | 7 | nessuna risposta e `outcome.counted` (30 giorni o più, `WAIT_DAYS`) | `senza_risposta` | `inviata` |
  | 8 | nessuna risposta, meno di 30 giorni | `in_attesa` | `inviata` |

  **Fase delle aperte (righe 4–8):** dallo stesso `Outcome`, quindi coerente con `outcome()` anche con `status_manual`
  (conta solo `status`). **Fase delle chiuse (righe 2–3): la più alta nella storia**, perché ritirate e rifiutate si
  segnano quasi sempre a mano (`set_status` mette `status_manual = True`) e `outcome()` con lo stato manuale non vede
  più il colloquio passato. Storia = eventi già caricati: `stato_manuale` (lo scrive `set_status` con `detail` = stato
  scelto), e, solo se **non** manuale, `risposta_*` (tranne `risposta_conferma`) e `interview_at`. `colloquio` se c'è
  `interview_at`, `risposta_colloquio` o `stato_manuale` con `colloquio`/`offerta`; altrimenti `risposta` se c'è una
  risposta o `stato_manuale` con `risposta`; altrimenti `inviata`. Una ritirata senza storia ha fase `inviata`; una
  rifiutata senza storia ha fase `risposta` (il rifiuto è una risposta, come in `REPLY_STATUS`). Gli stati non
  elencati (es. `serve_intervento`) non hanno una riga propria: decidono le righe 4–5 o, senza risposta, le 6–8.
  **Invarianti testate:** `inviate == offerte + Σn`; larghezze monotone (sotto). Il colloquio contato dal diagramma
  può superare `Funnel.colloqui` quando una candidatura con colloquio è stata chiusa a mano: il diagramma usa la storia,
  `outcome()` no (comportamento di oggi, non cambia in questa spec; annotato nella roadmap).
  Nessuna migrazione. Test di contratto in `backend/tests/dashboard/`: una per riga, più rifiutata-e-scaduta (vince
  rifiutata), scadenza nello stesso giorno dell'invio (non scaduta), scadenza illeggibile (`"entro marzo"` →
  ignorata), scadenza con ora e fuso (`"2026-11-30T23:30:00+00:00"` → giorno 30/11), scaduta dopo l'invio e 40 giorni
  senza risposta (`senza_risposta`, non `scaduta`), ritirata senza storia (fase `inviata`), ritirata a mano dopo
  `stato_manuale` = `colloquio` (fase `colloquio`), rifiutata a mano senza storia (fase `risposta`), manuale che
  contraddice gli eventi (gli eventi si ignorano), profilo vuoto → lista vuota. Il grafico non chiama «perdita» ciò
  che è `in_attesa`: le bande grigie sono rifiutata, ritirata, scaduta, senza risposta; «in attesa» ha una banda
  tratteggiata.
- **Client:** V4a rigenera il client con `scripts/client.sh` e committa `frontend/openapi.json` e
  `frontend/src/client/*` (il tipo si importa come `import type { Funnel } from "@/client"`, come oggi in
  `Funnel.tsx`); `prepr.sh` in CI verifica che sia allineato (`client.sh --verifica`). V4a è l'unica tappa del blocco
  parallelo che tocca il backend (§9), quindi il client non entra in conflitto; V4b parte dopo l'unione di V4a.
- Dove: `Dashboard/Funnel.tsx` (nuovo `Dashboard/FlowChart.tsx`: bande in SVG, puntini su canvas, caricato con `import()`).
- Contratto: `FlowChart({ funnel: Funnel, highlight?: "colloqui" })`. Larghezze: `inviate`; raggiunta la risposta =
  `inviate − Σn[fase = inviata]`; raggiunto il colloquio = `offerte + Σn[fase = colloquio]`; `offerte`. Monotone per
  costruzione.
- **Prima versione senza canvas** (V4b, 5 h): bande SVG e tabella; i puntini (V4c, 10 h) si aggiungono dopo.
- Ridotte e spente: bande ferme, niente puntini. Accessibilità: tabella nascosta con gli stessi numeri e gli esiti.
- Test: unità del calcolo delle bande (valori vuoti, zero, `Σn + offerte ≠ inviate` non valido → bande a zero e solo la
  tabella, `fermate` assenti); E2E spento: etichette, numeri ed esiti; E2E piene: `getAnimations()` sulle bande ha la
  durata di 700 ms alla risposta positiva e il canvas dei puntini è montato; fps nel job delle misure (3.4).
- V4c (10 h, non 6): puntini su canvas allineati alle bande SVG, solo in vista, con `devicePixelRatio`,
  ridimensionamento e la misura fps in CI.

**E7. Il grafico che si trasforma** (5 h, medio). Gli stessi segni passano da barre giornaliere a pile settimanali a
punti su una linea: ogni giorno vola dentro la sua settimana. Perché: continuità del dato tra giorno, settimana e
tendenza.
- Dove: `Dashboard/Trend.tsx` (oggi tre linee SVG); selettore «Giorni / Settimane / Linea» nella testata.
- Contratto: `Trend({ days, view?, onViewChange? })`; una funzione pura `trendGeometry(days, view, w, h)` che
  restituisce per ogni giorno `[x, y, larghezza, altezza]`; i segni sono `div` con `transform` e scala.
- Durata `--d-data` 640 ms, ritardo a cascata fino a 300 ms. Ridotte: dissolvenza del grafico. Spente: cambio secco.
- **Prima versione senza trasformazione** (V5a): selettore e tre viste con cambio secco; la trasformazione animata
  (V5b) si aggiunge dopo. Il modulo animato si carica con `import()`.
- Test: unità `trendGeometry` (somme delle pile = totali, nessun valore negativo, giorni mancanti = 0);
  E2E spento: totali delle settimane visibili con «Settimane»; E2E piene: i segni hanno `transform` con durata 640 ms e
  ritardo a cascata; E2E ridotte: solo dissolvenza.

**E8. Numeri chiave con profondità** (2 h, basso). I numeri di `Totals` hanno uno spessore (ombre a gradini, nessun
gradiente sul testo), salgono quando entrano in vista e la variazione su due settimane pulsa una volta.
Perché: gerarchia senza ingrandirli. L'app ha solo il tema scuro (`tokens.css`): contrasto verificato lì (≥ 4,5:1).
La profondità a gradini (`.num-depth`) entra **solo se uno screenshot a confronto, allegato alla PR, mostra che si
vede e non è «ombra gonfia»**; altrimenti cade e restano la salita in vista e la pulsazione (che già danno la
gerarchia). Mai nelle tabelle.
- Dove: `Dashboard/Totals.tsx` e `index.css` (classe `.num-depth`). Contratto: `CountUp` con `startOnView?: boolean`.
- Ridotte e spente: numero finale subito. Test: unità `startOnView`; E2E spento: valori finali; E2E piene: il numero
  cambia durante la salita (letto due volte a 200 ms); E2E ridotte: valore finale subito.

**E9. Micro-testi vivi** (1,5 h, basso). Una riga dice cosa fa l'app e cambia scorrendo in verticale: «Sto leggendo
Glassdoor…», «Trovati 3 annunci da 9». Usata da ricerca, indagine online, lettera e CV. Perché: avanzamento con
parole vere.
- Dove: nuovo `Common/LiveText.tsx` (`text: string`), in `SearchStatus`, `Jobs/Inquiry/*`,
  `Phases.tsx`. Durata 280 ms; il testo vecchio si toglie con un `setTimeout`, mai con `finished`.
- **Lettori di schermo:** la riga animata è `aria-hidden="true"`. Un'unica regione nascosta a parte
  (`role="status"`, `aria-live="polite"`) annuncia **solo inizio, fine ed errori** («Ricerca avviata», «Ricerca
  finita: 6 annunci», «Errore: …»), mai i passaggi intermedi.
- Ridotte: dissolvenza. Spente: cambio secco. Test: unità (un solo testo nel DOM dopo 300 ms; la regione riceve
  solo inizio, fine ed errori, 3 messaggi al massimo per un'indagine di 12 passaggi); E2E spento: testo finale
  dell'indagine finta; E2E piene: la riga che entra ha `transform` di 280 ms; E2E ridotte: solo `opacity`.

**E10. Profondità e luce sui riquadri** (4 h, medio). **Scelta C:** l'inclinazione 3D c'è **solo con il mouse**
(`pointer: fine`, `hover: hover`); sul telefono e al tocco **nessuna inclinazione**. Di serie c'è solo la **luce al
puntatore** (un gradiente radiale su bordo e superficie). L'inclinazione (al massimo 6°) è attiva solo su **3–4
riquadri** scelti (Totali, riquadro del voto nel dettaglio, schede dell'agenda, riquadro «Prima ricerca»), con la prop
`tilt`. Niente `translateZ` sul testo (resta nitido): l'inclinazione è su un solo piano, senza `preserve-3d`, e il
riquadro non crea un contesto di impilamento che rompa `overflow` o l'anello del fuoco. Perché: gerarchia fisica;
il riquadro sotto il puntatore si stacca.
- Dove: `components/Box` (prop `tilt?: boolean`, `light?: boolean`) e un hook `useTilt(ref)`. Luce = due `div` con
  gradiente radiale spostati con `transform`, ritagliati dal riquadro.
- Ridotte e spente: niente inclinazione né luce. Esclusi: finestre, tabelle, campi, tutto ciò che è touch.
- Test: unità `useTilt` (angolo massimo 6°, reset all'uscita, nessun effetto con `pointer: coarse`); E2E: clic e
  fuoco sul riquadro inclinato funzionano e il testo non ha `transform` 3D; E2E piene: il riquadro ha `transform` con
  `rotateX` dopo `mouse.move`; con emulazione touch non cambia; fps durante il movimento del mouse.

**E11. Sfondo che respira e vetro** (4 h, medio). Dietro l'app tre macchie di colore molto tenui (sabbia, ghiaccio,
verde) si spostano in circa 30 s; barra in alto, finestre e avvisi in vetro (finto, opaco al 92 %, su barre e avvisi;
vero sui dialoghi; differenza accettata in 3.4). Perché: profondità e livelli leggibili; il movimento è troppo lento
per distrarre.
- Dove: `Common/VivoLayers.tsx` (`Common/Aura.tsx`), `ui/dialog`, `AppToaster.tsx`, `StatusBar.tsx`, l'intestazione
  di `routes/_layout.tsx` (oggi `bg-background`, riga 125); token `--glass`.
- Ridotte: sfondo fermo, stesso vetro. Spente: sfondo fermo. L'aspetto del vetro non cambia mai da solo (3.4).
- Test: E2E spento e ridotte: nessuna animazione attiva su `.aura` (`getAnimations()` vuoto); E2E piene: l'aura ha
  un'animazione di 28 s, e a scheda nascosta (`visibilitychange` simulato) è in pausa; dopo 60 s finti senza input è
  in pausa e l'aspetto del vetro non cambia; barre e avvisi senza `backdrop-filter`, dialoghi con; aura in pausa a
  dialogo aperto; controllo visivo.

**E12. Scadenze e «Annulla» col tempo** (4 h, basso). «Scade tra 2 giorni» pulsa una volta al primo ingresso (non a
ogni visita: `sessionStorage`). L'avviso «Annuncio scartato · Annulla» mostra il tempo con **una sola vista**: una barra
che si svuota (in «piene» scorre; in «ridotte» e «spente» avanza a scatti di 1 s, senza transizione). **WCAG 2.2.1:**
il tempo **si ferma al passaggio del mouse e mentre l'avviso ha il fuoco**, e riparte all'uscita; in più
un'impostazione «Tempo per annullare: 5 s / 10 s / 30 s / finché lo chiudo» in Impostazioni → Generale (di partenza
10 s). Per i lettori di schermo c'è un testo fisso («Annulla disponibile per 10 s») annunciato una volta, mai il conto
che cambia. Perché: urgenza senza allarme; un tempo che conta, e che l'utente può allungare.
- Dove: `Dashboard/Agenda.tsx`, `Obligations/*`, `Jobs/saveUndo.ts`, `AppToaster.tsx`.
- Test: unità del conto alla rovescia (pausa con mouse e fuoco, impostazione); E2E spento: testo fisso e ripristino con
  «Annulla», avviso che resta con il mouse sopra; E2E piene: la barra ha un'animazione `transform` della durata
  dell'avviso; E2E ridotte: barra a scatti, nessuna transizione.

**E13. Il primo avvio: il segno che si costruisce** (3 h, basso). Alla prima apertura dell'app (una volta sola per
utente, chiave `searchjob:primo-avvio:<utente>`) il segno di SearchJob si costruisce in 2,4 s: prima la lente, poi le 10
tacche una a una, il nucleo e il punto arancio che si accende; poi si ferma in `idle`. È **breve e saltabile**: un clic,
un tasto o `Esc` lo chiudono subito, e con «ridotte»/«spente» non parte (il segno compare già finito). Non parte con
`prefers-reduced-motion: reduce` senza scelta esplicita (3.1). Perché: un benvenuto che racconta cos'è il segno, visto
una sola volta.
- Dove: `Common/FirstRun.tsx` (montato in `Common/VivoLayers.tsx` solo se la chiave manca), `Common/Logo.tsx`. Contratto:
  `lib/firstRun.ts`: `shouldPlay(userId): boolean`, `markDone(userId)`; `markDone` si chiama anche se si salta.
- **Non è un overlay a pagina intera e non ritarda il primo contenuto:** il segno si costruisce inline nella barra
  laterale mentre la pagina si carica (dopo il caricamento dei font, per evitare sfarfallio); nessuna scintilla, quindi
  non è uno dei 4 momenti.
- Stati vuoti e transizione di pagina: gli stati vuoti usano l'ingresso `rise` esistente (token `--d-enter`) con il
  segno in `idle`; la transizione di pagina resta quella di `lib/pageTransition.ts` (invariata, con rilevamento della
  funzione e cambio secco dove manca).
- Test: unità `shouldPlay`/`markDone` (archivio che lancia → non parte); E2E spento: segno finito subito e chiave
  salvata; E2E piene: le tacche hanno animazioni scaglionate e `Esc` le ferma; seconda apertura: non parte.

**E14. Scheletri di attesa vivi** (4 h, basso; tappa V2). L'attesa è il momento che si vede più spesso. Oggi
`components/ui/skeleton.tsx` disegna pezzi separati con `animate-shimmer`, che anima `background-position` (ridisegno
a ogni fotogramma) e fa luccicare ogni pezzo per conto suo. Diventa: lo scheletro ha **la forma della scheda vera**
(riga d'annuncio con il cerchio del voto, titolo, azienda e due etichette; scheda della Board; riquadro della
dashboard) e **una sola luce** che attraversa tutta la scheda in diagonale, un `::after` con gradiente mosso solo con
`transform: translateX` (compositore, niente ridisegno); le righe entrano a cascata (30 ms l'una, massimo 6); quando
arrivano i dati il contenuto sostituisce lo scheletro con una dissolvenza di 160 ms, senza salti (stesse altezze).
Perché: avanzamento; l'attesa sembra più breve e la pagina non salta.
- Dove: nuovo `Common/SkeletonShapes.tsx` (`JobRowSkeleton`, `BoardCardSkeleton`, `TileSkeleton`), usato da
  `Jobs/JobsView.tsx` (`LoadingRows`, riga ~140), `Applications/ApplicationsPage.tsx` (righe 80–83) e
  `Dashboard/DashboardView.tsx` (righe 82–87); `ui/skeleton.tsx` resta per gli altri 14 file e prende `data-busy`.
- Modi: «piene» luce che scorre (1,6 s) e cascata; «ridotte» niente luce né cascata, solo un respiro d'opacità lento
  (2 s, tra 0,6 e 1), che è un indicatore d'attività (§3.1); «spente» forma grigia ferma.
- Test: unità (forme con le stesse altezze delle schede vere, `data-skeleton` presente); E2E piene: il `::after` ha
  un'animazione `transform` di 1,6 s (`getAnimations({ subtree: true })`); spente: nessuna animazione, forma visibile.

### 4.2 Dopo

**D1. Mappa: onde dagli annunci nuovi** (4 h, medio). Le puntine nuove cadono al loro posto e mandano tre onde
concentriche una volta. Dove: `Jobs/JobsMap.tsx`, canvas sopra Leaflet, sincronizzato con zoom, spostamento e
gruppi di `leaflet.markercluster`. Ridotte e spente: puntine ferme, le nuove più chiare. Test: unità posizione
delle onde dopo uno zoom; E2E spento.

**D2. Suoni discreti** (3 h, basso). Vedi §7; ha una tappa sua (V7).

**D3. Dall'elenco al dettaglio** (5 h se si riprende, non nei totali) — **resta in «Dopo», con un motivo.** È l'effetto
più visibile ogni giorno, ma tocca il percorso più ripetuto dell'app (aprire un annuncio, cento volte al giorno) ed
è il punto dove un'animazione **perde clic**: con una View Transition la pagina, finché dura, è un'immagine
(`::view-transition`) sopra il DOM vero, quindi un clic in quei 150–280 ms non arriva al pulsante che l'utente vede;
in più, durante un FLIP lungo, il bersaglio si sposta sotto il puntatore. Prima di farlo servono i numeri di V2
(righe e FLIP in uso vero). **Rimedio previsto:** niente View Transition per questo passaggio; la riga si espande nel
dettaglio con `flip()` (§3.2) solo con `transform` e `opacity` sul DOM vero, che resta cliccabile da subito (il
puntatore colpisce ciò che si vede, anche trasformato); durata ≤ 200 ms; nessun `pointer-events: none`; con il tasto
o il clic successivo durante l'animazione l'animazione salta alla fine (`animation.finish()`). Test previsto: E2E che
clicca un pulsante del dettaglio 50 ms dopo l'apertura e verifica l'azione. Riuso: `expand-collapse` di
`GoogleChromeLabs/ui-element-samples` (Apache-2.0, §6).

**D4. Lettera e CV che si scrivono** (3 h, basso, proposta in attesa del capo, non nei totali). Quando l'AI scrive la
lettera o il CV, le parole compaiono in streaming con `LiveText`. Motivo: avanzamento. Dove: `Phases.tsx` e l'editor.

Restano idee minori non pianificate: spunte e interruttori animati (in parte esistono già: `check-pop`).

## 5. Modifiche a `docs/design/guida-stile.md` (incluse in questa PR)

| Oggi | Diventa |
|---|---|
| «Niente sfondi animati, particelle, parallasse, gradienti in movimento.» | Sfondo animato solo come «aura» lentissima (≥ 24 s) e ferma con «ridotte»; particelle solo nei 4 momenti; parallasse solo come luce al puntatore e, con il mouse (mai al tocco), inclinazione fino a 6° su 3–4 riquadri. |
| «Niente gradienti di colore (solo anello e shimmer), niente bagliori o `blur`.» | Gradienti radiali ammessi per aura, alone del premio e luce del puntatore; `backdrop-filter` solo per il vetro; bagliori solo nei 4 momenti. Il resto della regola resta. |
| «Arancio = lancetta, un solo uso.» | Invariata; in più la luce calda del voto 9–10 usa `--acc`, perché illumina la lancetta. |
| Elenco delle durate (direzione A). | Token di §3.3; premi fino a 1000 ms; ogni animazione passa da `lib/animate.ts`. |
| «Con `prefers-reduced-motion` tutto a 0,01 ms.» | Tre modi (§3.1); di partenza «piene» (scelta B), il sistema chiede solo un avviso una tantum. |

I 4 momenti importanti, unico elenco: risposta positiva, colloquio, prima ricerca del giorno, voto 9–10.
Aggiungerne uno richiede un ok del capo. **Test di motivo** per ogni effetto: nella PR si scrive quale tra cambiamento,
avanzamento, premio o gerarchia lo giustifica; se nessuno, l'effetto non entra.

## 6. Riuso

| Pezzo | Dove | Licenza | Uso |
|---|---|---|---|
| `useCountUp`, `formatCount` | `Common/CountUp.tsx` | progetto (AGPL-3.0) | numeri chiave, contatori |
| keyframe `fade-in`, `rise`, `list-in`, `bar-fill`, `check-pop`, `shimmer`, `pulse-dot`, `drawer` | `index.css` | progetto | restano; passano ai token |
| passaggio di pagina | `lib/pageTransition.ts` | progetto | invariato; con rilevamento della funzione |
| quadrante del voto | `Vote/Quadrant.tsx` | progetto | E3 |
| Leaflet, Leaflet.markercluster | `src/vendor/` | BSD-2, MIT (già annotate) | D1 |
| codice dell'anteprima v2 | artefatto in cima | scritto per SearchJob | flussi, trasformazione del grafico, suoni |
| particelle della festa (fisica, ciclo di disegno, pulizia del canvas) | `catdad/canvas-confetti`, `src/confetti.js` | ISC (verificata con `gh api`, 08/12/2026) | `lib/celebrate.ts` (V0b) |
| molla come `linear()` (campionamento e semplificazione dei punti) | `jakearchibald/linear-easing-generator`, `src/shared/App/useLinearSyntax.ts` e `useFullPointGeneration/processEasing.ts` | Apache-2.0 (verificata con `gh api`) | `spring` in `lib/animate.ts` (V0a) |
| FLIP ed espansione riga → dettaglio | `GoogleChromeLabs/ui-element-samples`, cartella `expand-collapse` (Paul Lewis) | Apache-2.0 (verificata con `gh api`) | `flip()` (V0a), D3 se si riprende |

Per queste tre: la tappa che le copia scrive `# Adattato da <progetto>/<percorso>` (in TS `// Adattato da …`) in cima al
file, `third_party/<progetto>/SOURCE.md` con commit e licenza e la riga in `docs/riuso/2026-12-08-searchjob-vivo.md`
(regola «Riuso open source» di AGENTS.md). Si copia il pezzo, non si aggiunge la dipendenza.

Nessuna dipendenza nuova: CSS, Web Animations API, View Transitions, SVG, Canvas 2D e Web Audio. `tw-animate-css`
resta solo per i componenti shadcn che già lo usano. Dalla ricerca (fonti in `docs/riuso/2026-12-08-searchjob-vivo.md`):
il test di Stripe («senza animazioni il flusso deve sembrare rotto»), la calma di Linear, niente animazioni su ciò
che si ripete cento volte al giorno (Raycast, E. Kowalski), la variante ridotta (Apple HIG, Vercel).

## 7. Suoni (D2)

- Sintetizzati con la Web Audio API, nessun file. Quattro suoni: «fonte letta» (tic 1400 Hz, 60 ms), «scheda
  spostata» (fruscio filtrato che sale, 260 ms), «risposta positiva» (due note, mi e si, 0,9 s), «prima ricerca del
  giorno» (do, mi, sol). Volume massimo 0,045.
- Spenti di base; interruttore «Suoni» in Impostazioni → Generale, separato dalle animazioni. L'`AudioContext` nasce
  solo dopo un clic dell'utente. Mai suoni per errori o avvisi ripetuti.
- `lib/sound.ts`: `playSound(name)`; nei test un `AudioContext` finto.
- **Criteri (tappa V7):** mai con scheda nascosta (`document.hidden`); se l'`AudioContext` è `suspended` si riprende
  solo dopo un gesto, altrimenti niente suono e nessun errore; il mute di sistema non è rilevabile dal browser, quindi
  volume massimo 0,045 e interruttore proprio; un solo suono per volta e distanza minima di 300 ms tra due suoni uguali;
  niente suoni in «spente»; le feste suonano solo se passano dalla coda (3.6).
  Test: unità con `AudioContext` finto (sospeso, scheda nascosta, due suoni ravvicinati, interruttore spento).

## 8. Rischi e limiti

- **Batteria e calore:** canvas e aura si fermano fuori vista, con la scheda nascosta, a finestra senza fuoco, dopo
  60 s senza input e con `saveData` (3.4); se i fotogrammi calano, solo una proposta «Passare a "Ridotte"?», mai un cambio da solo (3.4).
- **Telefono:** vetro pieno su `pointer: coarse` sotto 900 px; nessuna inclinazione (scelta C; il giroscopio è escluso e il lavoro
  mobile è sospeso dal 03/12/2026); niente festa se `navigator.connection.saveData`.
- **Accessibilità:** tre modi; nessun lampeggio sopra 3 volte al secondo (WCAG 2.3.1); i testi vivi `aria-hidden` con una regione
  a parte che annuncia solo inizio, fine ed errori (E9); il diagramma a flussi ha la sua tabella; il fuoco non si sposta per
  un'animazione.
- **Distrazione:** un solo premio per momento, la festa della ricerca una volta al giorno; niente animazioni sulle
  azioni da tastiera ripetute (palette, scorciatoie, filtri).
- **Accessibilità e scelta B:** ignorare `prefers-reduced-motion` per le «piene» di partenza è una **deroga voluta dal
  capo** (WCAG 2.3.3 è livello AAA); il rischio per chi è sensibile al movimento è attenuato dall'avviso una tantum,
  da ciò che `motionFlags` blocca senza scelta esplicita (festa a tutto schermo, aura, inclinazione, primo avvio, onde:
  tabella in 3.1) e dall'interruttore sempre a portata.
- **Limite noto:** `firstOfDay`, `eventId` delle feste e `primo-avvio` stanno in `localStorage`, quindi per browser: lo
  stesso utente su un altro PC o profilo rivede il primo avvio e può rivedere una festa.
- **Animatori fuori da `animate()`:** Leaflet, markercluster, `tw-animate-css`, `pageTransition` seguono i modi (3.1).
- **Test fragili:** gli E2E esistenti girano in «spente» (chiave scritta da `tests/auth.setup.ts` nello
  `storageState`, §4), così nessuno aspetta un'animazione; `scripts/e2e-schemi.sh` resta verde.
- **Feste in ritardo:** la fonte globale (§3.8) legge gli avvisi ogni 60 s, quindi una risposta positiva si festeggia
  fino a un minuto dopo l'arrivo. Accettato; se il capo lo vuole immediato serve un canale a spinta (oggi non c'è).

## Fasi (proposta di Carlo)

Le tappe restano le stesse (§9); qui si dice solo a quale fase appartiene ognuna (colonna «Tappa» della tabella). Il
capo usa la fase 1 e dà il suo parere prima che parta la fase 2.

- **Fase 1: la base e i 3 effetti più forti.** V0a e V0b (la base), poi la **ricerca viva** (V1, E1), il **flusso delle
  candidature** (V4a il dato, V4b le bande) e il **segno di SearchJob con la festa** (V3, E4 ed E5, con il primo
  avvio). Gli **scheletri vivi non stanno in V3 ma in V2** (E3, insieme a voto ed elenco): restano alla fase 2. V4b è
  incluso perché V4a da sola è solo il dato e non si vede nulla. Ore: 11 + 11 + 6 + 9 + 7 + 5 = **49 h, con il margine
  del 20 % circa 59 h**.
- **Fase 2: tutto il resto**, dopo il parere del capo sulla fase 1: V2 (elenco, voto, scheletri), V4c (puntini dei
  flussi), V5a e V5b (andamento), V6a e V6b (profondità, aura, vetro, tempo, misura fps bloccante e collaudo con le sei
  voci) e V7 (mappa e suoni). Ore: 10 + 10 + 5 + 7 + 11 + 9 + 7 = **59 h, con il margine (30 % su V4c, V6a, V6b; 20 %
  sulle altre) circa 74 h**.
- Le due fasi sommano circa 133 h, come il totale di §9. La misura fps in CI (V0b) parte con la fase 1 come avviso; la
  conferma dei 60 fps sul PC vero resta alla prova del capo dopo V6b, quindi in fase 2.

## 9. Tappe

Una PR per tappa. Ore rifatte dopo tre critici: V0 e V6 divise in due (circa 20 h ciascuna), V4a con il passaggio unico
e il client, V4c a 10 h, V2 con gli scheletri. Margine del 20 %, del 30 % sulle tappe grafiche (V4c, V6a, V6b). Le ore
comprendono i test dei tre modi, la CI e le ripetizioni piccole.

**File condivisi: chi li tocca e in che ordine.**
- `index.css`: V0a scrive le regole dei modi e importa una sola volta un file CSS per tappa, vuoto (`styles/vivo-v1.css`
  … `vivo-v7.css`); ogni tappa scrive solo nel proprio (V6a e V6b, in fila, in `vivo-v6.css`).
- `routes/_layout.tsx` (layout con accesso, dove già stanno `NoticesButton` e `GlobalProgress`): V0b monta un solo
  componente, `Common/VivoLayers.tsx` (festa, fonte delle feste, aura e primo avvio, questi due pigri); V3 e V6a
  modificano `VivoLayers.tsx`; V6a tocca solo la classe dell'intestazione. Non `__root.tsx`: serve anche la pagina
  d'accesso, senza profilo attivo.
- E2E: V0a scrive la chiave del modo in `tests/auth.setup.ts` e crea `tests/utils/motion.ts` (`withMotion`); le altre
  tappe mettono i propri aiuti in `tests/utils/vivo-<tappa>.ts`.
- `lib/activity.ts` e `lib/celebrate.ts`: contratto fissato da V0b; V1 e V3 li usano senza modificarli.
- Client generato (`frontend/openapi.json`, `frontend/src/client/*`): lo rigenerano solo V0b (`Notizia.festa`) e V4a
  (`Funnel.fermate`), mai in parallelo tra loro.
- `Settings/GeneralSection.tsx` e `fields/generale.ts`: V0a («Animazioni»), V6b («Tempo per annullare»), V7 («Suoni»),
  in fila.

| Tappa | Effetti | File che tocca | Ore |
|---|---|---|---|
| V0a Movimento, base (fase 1) | §3.1–3.3, `canvasLayer` (3.5), `Busy`, animatori esterni, test del CSS, chiave del modo negli E2E | `lib/motion.ts`, `lib/motionCatalog.ts`, `lib/animate.ts`, `lib/canvasLayer.ts`, `Common/Busy.tsx` e i 10 file con `animate-spin` (`AgentErrors/AgentErrorCard.tsx`, `Applications/SendPreviewDialog.tsx`, `Common/Phases.tsx`, `Jobs/AddJobDialog.tsx`, `Monitor/EventRow.tsx`, `Profile/ProfileLetter.tsx`, `Sources/Learn/LearnDialog.tsx`, `ui/button.tsx`, `ui/progress.tsx`, `ui/sonner.tsx`), `Common/CountUp.tsx` (solo la lettura del modo), `Profile/DocumentReading.tsx`, `Collaudo/tema.css`, `tokens.css`, `index.css`, `styles/vivo-v*.css`, `Settings/GeneralSection.tsx`, `fields/generale.ts`, `lib/pageTransition.ts`, `Jobs/JobsMap.tsx` (solo opzioni Leaflet), `tests/auth.setup.ts`, `tests/utils/motion.ts` | 11 |
| V0b Feste, attività e misure (fase 1) | 3.4 (`motionGuard`, job delle misure in CI, JS iniziale), 3.6, 3.7, 3.8, `LiveText` | `lib/celebrate.ts`, `lib/activity.ts`, `lib/motionGuard.ts`, `Common/CelebrationLayer.tsx`, `Common/CelebrationFeed.tsx`, `Common/LiveText.tsx`, `Common/VivoLayers.tsx`, `Common/Logo.tsx` (solo lo stub `data-st`), `Notices/noticesQuery.ts`, `Notices/NoticesButton.tsx` (solo l'uso di `noticesQuery`), `routes/_layout.tsx` (monta `VivoLayers`); backend `notifications/models.py`, `notifications/service.py`, `mail/replies.py`, `dashboard/avvisi.py`, migrazione `0131_notifica_festa.py`, test della migrazione, `backend/tests/notifications/*`; `frontend/openapi.json`, `frontend/src/client/*`; `.github/workflows/vivo-misure.yml`, `tests/vivo-misure.spec.ts`, `playwright.config.ts` (`grepInvert`) | 11 |
| V1 Ricerca (fase 1) | E1, E9 nella ricerca e nell'indagine | `Jobs/SearchStatus.tsx`, `SearchDetails.tsx`, `useSearchRun.ts`, `Jobs/Inquiry/*`, `Common/Phases.tsx`, `styles/vivo-v1.css`, `tests/utils/vivo-v1.ts` | 6 |
| V2 Elenco, voto e attese (fase 2) | E2, E3, E14 | `Jobs/JobsView.tsx`, `JobRow.tsx`, `Vote/*`, `Common/SkeletonShapes.tsx`, `ui/skeleton.tsx`, `Applications/ApplicationsPage.tsx`, `Dashboard/DashboardView.tsx`, `styles/vivo-v2.css`, `tests/utils/vivo-v2.ts` | 10 |
| V3 Segno, festa, primo avvio (fase 1) | E4, E5, E13 | `Common/Logo.tsx`, `Common/FirstRun.tsx`, `lib/firstRun.ts`, `Common/VivoLayers.tsx`, `Sidebar/*`, `Common/GlobalProgress.tsx`, `Applications/Board.tsx`, `ApplicationDetail.tsx`, `styles/vivo-v3.css`, `tests/utils/vivo-v3.ts` | 9 |
| V4a Dato dei flussi (fase 1) | E6, backend (scelta A) e client | `backend/searchjob/insights/metrics.py`, `dashboard/service.py`, `backend/tests/dashboard/*`, `backend/tests/insights/*`, `frontend/openapi.json`, `frontend/src/client/*` | 7 |
| V4b Flussi, bande (fase 1) | E6, SVG e tabella | `Dashboard/Funnel.tsx`, `Dashboard/FlowChart.tsx`, `styles/vivo-v4.css`, `tests/utils/vivo-v4.ts` | 5 |
| V4c Flussi, puntini (fase 2) | E6, canvas | `Dashboard/FlowChart.tsx`, `Dashboard/FlowDots.ts` | 10 |
| V5a Andamento, base (fase 2) | E7 (viste senza animazione), E8 | `Dashboard/Trend.tsx`, `Dashboard/Totals.tsx`, `Common/CountUp.tsx`, `styles/vivo-v5.css`, `tests/utils/vivo-v5.ts` | 5 |
| V5b Andamento, trasformazione (fase 2) | E7 animato | `Dashboard/Trend.tsx`, `Dashboard/trendGeometry.ts` | 7 |
| V6a Profondità, aura e vetro (fase 2) | E10, E11, prova del vetro finto (3.4) | `components/Box/Box.tsx`, `lib/useTilt.ts`, `Common/Aura.tsx`, `Common/VivoLayers.tsx`, `ui/dialog.tsx`, `Common/AppToaster.tsx`, `Common/StatusBar.tsx`, `Sidebar/AppSidebar.tsx` (solo lo sfondo), `routes/_layout.tsx` (solo l'intestazione), `styles/vivo-v6.css`, `tests/utils/vivo-v6.ts` | 11 |
| V6b Tempo, impostazioni e collaudo (fase 2) | E12, «Tempo per annullare», misura fps bloccante (se il criterio di 3.4 è rispettato), 6 voci del collaudo | `Dashboard/Agenda.tsx`, `Obligations/*`, `Jobs/saveUndo.ts`, `Common/AppToaster.tsx`, `Settings/GeneralSection.tsx`, `fields/generale.ts`, `.github/workflows/vivo-misure.yml`, `docs/collaudo/voci.json`, `docs/collaudo/gruppi.json`, `styles/vivo-v6.css` | 9 |
| V7 Mappa e suoni (fase 2) | D1, D2 | `Jobs/JobsMap.tsx`, `lib/sound.ts`, `Settings/GeneralSection.tsx`, `styles/vivo-v7.css`, `tests/utils/vivo-v7.ts` | 7 |

**Perché V0 e V6 valgono circa 20 h ciascuna.** V0a: cinque moduli nuovi con i loro test, le regole CSS dei tre modi
con il catalogo e il suo test, 10 file di spinner, due lettori diretti del sistema, Leaflet, l'interruttore e gli
E2E di mappa e dialogo nei tre modi (11 h). V0b: un contratto backend con la migrazione 0131 e il suo test di upgrade e downgrade, sei test e client rigenerato, la
fonte delle feste con coda e lucchetto, `activity` con i timeout, `motionGuard` e un workflow CI nuovo con il suo
spec di misura (11 h). V6a: inclinazione e luce su 3–4 riquadri, aura con le sue pause, vetro in cinque punti e la
prova del contrasto (11 h). V6b: conto alla rovescia accessibile con pausa, impostazione nuova, passaggio a bloccante
con il conteggio delle 10 esecuzioni e le sei voci del collaudo (9 h).

**Somma Subito (V0a–V6b): 11 + 11 + 6 + 10 + 9 + 7 + 5 + 10 + 5 + 7 + 11 + 9 = 101 h. Con il margine: 30 % su V4c,
V6a e V6b (30 h → 39 h) e 20 % sulle altre (71 h → 85,2 h) fa 124 h.** Dopo (V7, D1 4 h + D2 3 h): 7 h, con il 20 %
8,4 h. **Totale con V7: circa 133 h.** Intervallo realistico del Subito: 110–135 h. D3 (5 h se si riprende) e D4 sono
fuori dai totali. Storia della stima: 39,5 h prima del primo critico, 87 h dopo il secondo; 100 h prima della
migrazione 0131 e del suo test (+1 h in V0b).

**Ordine e dipendenze.** V0a per prima, da sola; poi V0b, da sola (usa `lib/motion.ts` e rigenera il client). Poi
**V1, V2, V3, V4a e V5a in parallelo**: i file propri sono disgiunti (tabella sopra) e V4a è l'unica che tocca backend e
client. V4b dopo V4a (usa il tipo nuovo), V4c dopo V4b (stesso file), V5b dopo V5a (stesso file). V6a dopo V3
(`VivoLayers.tsx`, `Sidebar/*`); V6b dopo V6a (`AppToaster.tsx`, `vivo-v6.css`); V7 dopo V6b (`GeneralSection.tsx`).

## 10. Test

- **TDD:** prima il test, poi il codice. Unità con `bun test` in `frontend/tests/unit/` (`movimento-*.test.ts(x)`);
  un test di contratto backend per `festa` (§3.8) e uno per `fermate` (E6).
- **Cosa si prova in unità e cosa solo in E2E.** Le unità girano con happy-dom (`frontend/bunfig.toml`, preload
  `tests/unit/preload.ts`); la versione installata è la 21.0.4 (`node_modules/happy-dom/package.json`, verificata
  l'08/12/2026): ha `Element.animate()` e `getAnimations()` per le animazioni create da script (registra keyframe e
  opzioni), ma non calcola le animazioni e le transizioni dei fogli di stile e non disegna; `getContext()` del canvas
  restituisce `null` senza un adattatore; `IntersectionObserver.observe()` non fa nulla (non richiama mai). Aiuti che
  esistono già in `tests/unit/dom.tsx`: orologio finto (`setTimeout` e `requestAnimationFrame` a 16 ms, `advance(ms)`)
  e `matchMedia` con «riduci movimento». Aiuto nuovo di V0a, `tests/unit/movimento-dom.ts`: contesto 2D finto che
  conta le chiamate di disegno, `navigator.locks` finto, interruttore di `document.hidden` con `visibilitychange`. Per
  questo `canvasLayer` e `celebrate` ricevono contesto e osservatore di visibilità come parametri (di serie quelli veri).

  | In unità (decisioni, stati, modi) | Solo in E2E (Chromium vero) |
  |---|---|
  | chiavi delle impostazioni, `motionFlags`, avviso di sistema | animazioni e transizioni CSS che girano davvero e le loro durate (`getAnimations()` restituisce anche `CSSAnimation` e `CSSTransition`) |
  | `animate()`: quali keyframe e opzioni, o nessuna animazione, per modo (spia su `el.animate`) | View Transitions e passaggio di pagina |
  | `flip`: spostamenti calcolati (`getBoundingClientRect` finto); `spring`: la stringa `linear()` | canvas montato e disegno reale; `IntersectionObserver` vero |
  | coda, deduplicazione, tetto e lucchetto delle feste; regola della fonte (§3.8) | Leaflet e markercluster nei tre modi |
  | priorità e timeout di `activity`; `motionGuard` con intervalli di fotogramma forniti | `backdrop-filter` presente solo sui dialoghi; inclinazione con `mouse.move` |
  | `canvasLayer`: tetto DPR, contesto nullo saltato, fermo a scheda nascosta o fuori vista | clic durante un'animazione |
  | geometrie pure (`trendGeometry`, bande dei flussi), conto alla rovescia con pausa | fps e JS iniziale (solo nel job delle misure, 3.4) |
  | test del CSS (testo dei file, §3.1) | |

- **E2E, schema contenuto.** Ogni effetto ha: il test funzionale, che è già il test «spente» (modo di serie degli E2E,
  §4); un test «piene» (`withMotion(page, "piene")`) che legge `getAnimations()` e controlla proprietà e durata **senza
  aspettarne la fine**; «ridotte» non per effetto ma **un giro per pagina** (Annunci, Candidature, Dashboard,
  Impostazioni) che fa partire gli effetti della pagina e verifica che le animazioni presenti siano solo `opacity` con
  durate ≤ 160 ms, più gli indicatori d'attività. I modi stanno in un solo spec per pagina, con un `test.describe` per
  modo. Gli scheletri di attesa e gli elementi disabilitati (opacità voluta) si escludono con `data-skeleton` e
  `aria-disabled`. Uno spec generale «piene» controlla che nulla resti a metà (nessun elemento con `opacity` < 1 dopo
  2 s, fuori da scheletri, disabilitati e feste). Animatori esterni (3.1): mappa e dialogo nei tre modi in un test
  parametrizzato.
- **Tempo di CI stimato.** Oggi (esecuzione 47951403371 su `main`, 08/12/2026) le 3 parti E2E durano 16–24 min ciascuna
  con 3 giri, per circa 350 test in 77 file: in media circa 3 s per test e giro. Test E2E nuovi in tutto il blocco:
  circa 14 «piene», 4 giri «ridotte», 4 di base (mappa e dialogo, indicatori, `reduce` senza scelta, primo avvio x 2);
  i test «spente» sono per lo più quelli funzionali che servono comunque. Circa 22–36 test in più, cioè +6–10 %:
  **+1,5–2,5 min per parte con 3 giri**, +0,5–1 min in bozza (1 giro, solo Linux). **Tetto:** ogni PR del blocco scrive
  la durata della parte E2E più lenta contro l'ultima esecuzione su `main`; se la crescita sommata supera +4 min per
  parte, i test «piene» passano al job delle misure (Linux, un giro) ed escono dai 3 giri.
- **60 fps:** solo in CI, una soglia (p95 ≤ 25 ms), avviso fino a V6b; la sola prova su un PC vero, e la conferma dei 60 fps, è il
  collaudo del capo (3.4, voce 6).
- **Primo avvio vero:** un E2E con `page.addInitScript` che toglie la chiave `searchjob:movimento:<utente>` verifica
  che il modo sia «piene» e che `readMotion` legga la chiave; un altro con la chiave `ridotte` e `spente` verifica che
  l'app la rispetti. `withMotion` scrive la chiave nel `localStorage` (non solo `data-motion`) prima del caricamento,
  così il test passa dal codice reale.
- **Controllo visivo:** a fine tappa, schermate a 390 e 1280 px nei tre modi, prese in CI dal job delle misure e
  salvate come artefatto (mai sul PC), confrontate con l'anteprima v2.
- I test non usano provider reali né suoni veri (`AudioContext` e canvas finti).

## 11. Scelte del capo (08/12/2026)

Decise dopo il critico (6,5) e applicate in tutta la spec:
- **A. Dettaglio vero (decisa).** Il backend fornisce per ogni candidatura dove si è fermata (rifiutata, ritirata,
  scaduta, senza risposta, in attesa); le perdite non si calcolano per differenza. Contratto in E6 sul `Funnel` della
  dashboard, tappa V4a, circa 7 h (logica in `insights/metrics.py`).
- **B. Al primo avvio sempre «piene» (decisa),** finché il capo non cambia l'impostazione (`MOTION_DEFAULT`).
  `prefers-reduced-motion` resta solo come avviso una tantum e come blocco di ciò che è nella tabella `motionFlags`
  (3.1) senza scelta esplicita.
- **C. Inclinazione 3D solo con il mouse (decisa).** Sul telefono nessuna inclinazione (E10).

## 12. Verifiche nel codice

Controllate l'08/12/2026 su `main` (c15f49b1) con `grep` e lettura dei file; i numeri di riga sono di quel giorno.

| Contratto o fatto | File e simbolo |
|---|---|
| Notifiche: modello, `kind`, nessun campo `festa` oggi | `backend/searchjob/notifications/models.py::Notification` |
| `notify()`, doppione nelle 24 ore, tipi sicuri | `backend/searchjob/notifications/service.py::notify`, `DEDUP`, `SAFE_TITLE` |
| Risposta dalla posta → notifica `colloquio` / `serve_intervento` / `risposta` | `backend/searchjob/mail/replies.py::_apply` (righe ~218–240), `_STATUS`, `_RANK` |
| Promemoria con lo stesso `kind == "colloquio"` | `backend/searchjob/notifications/reminders.py::interview_reminders` |
| Avvisi al frontend: `Notizia`, `_news`, rotta | `backend/searchjob/dashboard/avvisi.py::Notizia`, `_news`, `AvvisiOut`; rotta in `dashboard/api.py` (`/api/v1/profiles/{profile_id}/avvisi`) |
| Flusso globale nel frontend, ogni 60 s, su ogni pagina | `frontend/src/components/Notices/NoticesButton.tsx` (query `[K.notices, id]`, `refetchInterval: 60000`), montato in `frontend/src/routes/_layout.tsx` |
| Prima lettura senza arretrati (modello per la fonte delle feste) | `frontend/src/components/Notices/browserNotices.ts::freshNotices` |
| Link della notifica → parametri | `frontend/src/components/Notices/links.ts::splitLink` |
| `useAppEvents` è per una sola candidatura | `frontend/src/components/Applications/useAppEvents.ts` (`[K.events, appId]`) |
| `lib/sse.ts` solo per la chat; `useLiveStream` per Monitor, Collaudo e ricerca | `frontend/src/lib/sse.ts`, `frontend/src/hooks/useLiveStream.ts` |
| Spostamento a mano: mutazioni e rotta | `Applications/Board.tsx` (`move`, `ApplicationsService.setStatus`), `ApplicationDetail.tsx` (`status`); `backend/searchjob/api/routes/applications.py::set_status`, `StatusIn` (evento `stato_manuale`, nessuna notifica) |
| Scheda della Board | `Applications/Board.tsx`, `<article data-testid="scheda-candidatura">` |
| `outcome()`, una query per candidatura; costanti | `backend/searchjob/insights/metrics.py::outcome` (riga 52), `WAIT_DAYS` = 30, `POSITIVE_STATUS`, `REPLY_STATUS`, `Outcome` |
| Chiamanti di `outcome()` | `insights/experiments.py`, `insights/proposals.py`, `insights/metrics.py::group_rates`, `api/routes/insights.py`, `dashboard/service.py::dashboard` |
| L'imbuto disegnato è quello della dashboard | `backend/searchjob/dashboard/service.py::Funnel` (riga 65), `dashboard()` (riga ~293), `_jobs()`; `frontend/src/components/Dashboard/DashboardView.tsx` (riga 225) → `Dashboard/Funnel.tsx` (`import type { Funnel } from "@/client"`) |
| `InsightFunnel` mostrato solo come numeri nella pagina Insight | `backend/searchjob/api/routes/insights.py::InsightFunnel`; `frontend/src/components/Insights/InsightsView.tsx` (righe 129–133) |
| `expires_at` stringa e lettura del giorno | `backend/searchjob/jobs/models.py::JobPosting.expires_at` (riga 30), `jobs/deadlines.py::_day`, `applications/calendar_feed.py::_day`; giorno a Roma: `core/clock.py::local_date` |
| Contatore di query nei test | `backend/tests/core/test_velocita_t4.py` (`event.listen(engine, "before_cursor_execute", …)`) |
| Client generato e verifica in CI | `scripts/client.sh` (`--verifica` in `prepr.sh`), `frontend/package.json` (`generate-client`), `frontend/src/client/*` |
| Lettori diretti di `prefers-reduced-motion` | `frontend/src/index.css` (riga 318), `components/Collaudo/tema.css` (riga 984), `components/Profile/DocumentReading.tsx::useReducedMotion`, `components/Common/CountUp.tsx` (riga 20) |
| 10 `@keyframes` e `animate-shimmer` | `frontend/src/index.css` (righe 188–300) |
| 10 usi di `animate-spin` | i 10 file elencati in V0a |
| Scheletri | `frontend/src/components/ui/skeleton.tsx::Skeleton` (17 file lo usano); `Jobs/JobsView.tsx::LoadingRows` |
| Impostazione per utente in `localStorage` | `frontend/src/lib/textSize.ts::readTextSize`, `saveTextSize`; `Settings/GeneralSection.tsx::TextSizePicker` |
| E2E: `storageState` e accesso | `frontend/playwright.config.ts` (progetto `chromium`), `frontend/tests/auth.setup.ts`; `tests/config.ts` ha solo le variabili d'ambiente |
| happy-dom: WAAPI sì, canvas `null`, IO vuoto | `frontend/bunfig.toml`, `frontend/tests/unit/dom.tsx`; `happy-dom` 21.0.4 (`Element.animate`, `HTMLCanvasElement.getContext`, `IntersectionObserver.observe`) |
| CI: parti e giri E2E, blocco con un rosso | `.github/workflows/check.yml` (job `giri`, `e2e`), `scripts/e2e.sh` (argomenti a `playwright test`, riga 64), `scripts/controlli_pr.py::_mergeable` |
| Voci del collaudo | `docs/collaudo/voci.json`, `docs/collaudo/gruppi.json` |
| Licenze del riuso | `gh api repos/<progetto>` (ISC, Apache-2.0, Apache-2.0) |
