# SearchJob vivo: animazioni ed effetti — Specifica

Data: 08/12/2026. Stato: **bozza corretta dopo due critici (6,5 e 7,5) e le scelte del capo dell'08/12, da approvare**. Anteprima approvata (v2): https://claude.ai/artifact/EysKLwYVM2vHen445tWJEL.
Ricerca con le fonti: `docs/riuso/2026-12-08-searchjob-vivo.md`. Grafica: `docs/design/guida-stile.md` (variante F) e
`frontend/src/styles/tokens.css`. Regole: `AGENTS.md`. Quasi tutto frontend; un solo campo in più nell'API degli insight (E6, tappa V4a).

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

## 3. Base comune (tappa V0)

### 3.1 Modo del movimento
- `frontend/src/lib/motion.ts`, sul modello di `lib/textSize.ts`: `MotionMode = "piene" | "ridotte" | "spente"`,
  `readMotion(userId)`, `saveMotion(userId, mode)`, `applyMotion(mode)`. Chiave `searchjob:movimento:<utente>` in
  `localStorage`. **Scelta B:** se la chiave manca o non si legge, il modo è **«piene»**, qualunque sia il sistema,
  finché il capo non cambia l'impostazione di partenza (una sola costante, `MOTION_DEFAULT`). Il modo va in
  `document.documentElement.dataset.motion`.
- **Convivenza con `prefers-reduced-motion` (accessibilità, WCAG 2.3.3).** Il sistema non cambia il modo scelto o di
  partenza; resta solo come rispetto minimo: con `reduce` e **senza** una scelta esplicita dell'utente, la prima volta
  compare un avviso discreto, una sola volta («Il tuo sistema chiede meno movimento. Passare a "Ridotte"?», con
  «Sì» e «No, tieni piene»); la risposta si salva come scelta esplicita. Con `reduce` non partono mai il momento «wow»
  del primo avvio (E13), l'aura e la festa a tutto schermo finché la scelta non è esplicita. Con una scelta esplicita
  dell'utente decide l'interruttore, sempre. Test: unità sulle quattro combinazioni (sistema `reduce` sì/no x scelta
  presente/assente).
- Interruttore «Animazioni: Piene / Ridotte / Spente» in Impostazioni → Generale (`GeneralSection.tsx`, campo in
  `fields/generale.ts`), accanto a «Dimensione del testo». Sotto: «Di partenza: piene». Si può raggiungere anche
  dalla proposta di degrado (3.4) e dalla palette dei comandi.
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
  secco dove non c'è (Firefox); (4) `useCountUp` e ogni `requestAnimationFrame` leggono il modo. Test: un'unità che
  scorre il CSS e fallisce se una `animation`/`transition` non ha la sua regola in `data-motion`; un E2E per modo che
  apre la mappa e il dialogo e verifica `getAnimations()`.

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
  moto. Quindi: (a) **barra in alto, barra laterale e avvisi hanno vetro «finto»**: colore semitrasparente all'80 %,
  bordo di luce e rumore statico (immagine in CSS), senza `backdrop-filter`; poiché le macchie sono già sfocate,
  l'aspetto è lo stesso del vetro vero e costa zero a ogni fotogramma; (b) **dialoghi e pannelli a comparsa hanno
  vetro vero** (`backdrop-filter: blur`), perché sotto un dialogo c'è lo scrim e l'aura è messa in pausa mentre è
  aperto (sotto non c'è moto); (c) l'aspetto del vetro **non cambia mai da solo** (né dopo 60 s, né in base al modo):
  cambia solo la pausa dell'aura. Con `pointer: coarse` sotto 900 px il vetro vero dei dialoghi diventa pieno al 92 %.
  Il costo del blur dei dialoghi si misura **in V0** (scheda manuale su un PC vecchio); se è alto, anche i dialoghi
  passano al vetro finto.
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
- **Soglia dei 60 fps (obiettivo):** durante un effetto, **p95 del tempo tra due fotogrammi ≤ 16,7 ms** e nessun
  fotogramma sopra 50 ms. Misura **locale e ripetibile**: `scripts/misure.sh fps` apre l'app in Chromium con CPU
  throttling 4x (CDP `Emulation.setCPUThrottlingRate`), registra 3 s per effetto con `requestAnimationFrame` e
  `PerformanceObserver` (`long-animation-frame`), mediana del p95 su 5 giri, e scrive il numero nella PR. Si compila
  anche una scheda manuale su un PC vecchio a fine di V3, V4 e V6.
- **In CI il test fps non blocca mai all'inizio: è solo un avviso** (commento nella PR, `continue-on-error`), perché
  il runner condiviso è rumoroso e AGENTS.md vuole 8 controlli verdi su 8. La metrica in CI è **relativa**: rapporto tra
  il p95 con l'effetto e il p95 a pagina ferma nello stesso job (soglia ≤ 1,5). **Passa a bloccante in una tappa
  precisa: la PR di V6**, solo se le ultime 10 esecuzioni su `main` hanno avuto tutte rapporto ≤ 1,3 (criterio
  misurabile, registrato nella PR di V6); altrimenti resta avviso e lo si scrive nella roadmap.
- **Degrado automatico (proposta, mai un cambio da solo; coerente con la scelta B del capo):** `lib/motionGuard.ts`
  (caricato con `import()`) osserva i fotogrammi **solo mentre un effetto è attivo** (non il carico normale di React o
  della mappa). Se 3 finestre di 60 fotogrammi hanno p95 > 33 ms, in **almeno 2 sessioni diverse** e **mai alla prima
  sessione** (mai al primo avvio), compare un avviso discreto «L'app è lenta su questo computer. Passare a "Ridotte"?
  [Sì] [No, tieni piene]»; il modo non cambia finché l'utente non risponde «Sì». «No» non richiede per 30 giorni. È
  una proposta, non una deroga: l'impostazione dell'utente (e il default «piene») non si tocca mai da sola. Test di
  unità con il cronometro finto (nessun cambio senza risposta; nessun avviso alla prima sessione).
- **Budget di JS per gli effetti:** in V0 si **misura il JS iniziale di partenza** con `scripts/misure.sh` e lo si scrive
  nella PR; il budget si fissa lì, sulla misura, e non a priori. Si prevede: nucleo iniziale (`motion`, `animate`,
  `activity`, `Logo` animato) circa 6 KB gzip; tutto il resto con `import()`: `celebrate` e il suo canvas, `FlowChart`,
  `Trend` animato, `Aura`, `FirstRun`, `motionGuard`, `sound`, `useTilt`. Soglie: crescita del JS iniziale ≤ la
  misura del nucleo più 2 KB di margine; ogni modulo pigro ≤ 20 KB gzip. Nessuna dipendenza nuova.

### 3.5 Contratto minimo di ogni canvas
Checklist in V0 (`lib/canvasLayer.ts`, con test di unità): `devicePixelRatio` (tetto 2) e ridimensionamento con
`ResizeObserver`; `aria-hidden="true"`, `pointer-events: none`; z-index dai token (`--z-aura` 0, `--z-map-wave` 450,
`--z-celebrate` 9000, sotto i dialoghi); contesto 2D nullo (si salta in silenzio); un solo
`requestAnimationFrame`; pulizia allo smontaggio. Le onde su Leaflet stanno in un pannello della mappa
(`map.createPane`) e non intercettano i clic.

### 3.6 Feste: coda, deduplicazione e limite
`lib/celebrate.ts` ha una **coda con un solo premio per volta**:
- ogni festa ha un `eventId` (id della candidatura + stato, o chiave del giorno) memorizzato in `localStorage`
  (ultimi 200): lo stesso evento **non si festeggia due volte**, nemmeno dopo un ricaricamento o una sincronizzazione;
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

## 4. Gli effetti

Formato per ogni effetto: dove va, contratto, durata, «ridotte» / «spente», test. «E2E spento» = lo spec E2E apre la
pagina con `data-motion="spente"` (fixture `motionOff` in `frontend/tests/config.ts`) e verifica lo stato finale.
«E2E piene» = apre la pagina con `data-motion="piene"` (fixture `motionFull`), fa partire l'effetto e verifica con
`element.getAnimations()` il nome o la durata attesi, **senza aspettarne la fine**. «E2E ridotte» = stessa cosa, con
sole dissolvenze e durate ridotte. Ogni effetto ha i tre test (§10). Ogni PR di effetto riempie la casella del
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

**E5. Il colloquio arriva: festa con luce** (3 h, basso). **Trigger:** un evento di `useAppEvents` che porta una candidatura
a stato `colloquio` o `offerta`, oppure un evento `risposta_colloquio` / `risposta_documenti` (le stesse categorie che
`insights/metrics.py` conta come positive); il nome esatto dell'evento si verifica nel codice all'inizio di V3, prima
di scrivere. **Solo transizioni nuove** (non lo stato al caricamento: lo copre la deduplicazione di 3.6). **Origine:** il
rettangolo della scheda se la Board è visibile; altrimenti (altra pagina) l'angolo del segno nella barra laterale; il
volo `flip` solo con la Board aperta. La festa vale in tutta l'app. Con errore o evento senza dati: nessuna festa.
Quando succede: spunta che si gonfia, alone verde, frammenti geometrici che saltano e ricadono, data del
colloquio che sale; il segno festeggia. Perché: premia il risultato più importante.
- Dove: `Applications/Board.tsx`, `ApplicationDetail.tsx`, `useAppEvents.ts`. La scheda vola nella colonna nuova
  con la molla (`flip` + `spring`), le altre si ricompattano.
- Contratto: `lib/celebrate.ts`: `celebrate(origin: DOMRect | {x,y}, kind: "ok" | "acc")`, un canvas unico a
  tutto schermo (`Common/CelebrationLayer.tsx` montato in `__root.tsx`, contratto 3.5), 70 particelle al massimo, si ferma
  da solo; coda e deduplicazione come in 3.6.
- Durate: molla circa 550 ms, festa 1000 ms. Ridotte: alone in dissolvenza, niente particelle né molla.
  Spente: niente.
- Test: unità `celebrate` con canvas finto (nessuna particella con «ridotte» e «spente»; coda, deduplicazione, tetto);
  E2E spento: scheda nella colonna «Colloquio» e testo della data; E2E piene: la scheda ha un'animazione `transform` di
  circa 550 ms e il canvas di festa è montato; E2E ridotte: solo `opacity`; fps (3.4) durante la festa.

**E6. Flussi vivi delle candidature** (16 h in tre tappe, con il backend, medio). L'imbuto diventa un diagramma a
flussi: inviate → risposte → colloqui → offerte, con le perdite in grigio, **ognuna con il suo vero motivo**. Puntini
scorrono lungo le bande in proporzione ai numeri, solo mentre il grafico è in vista; una risposta positiva manda
un'ondata verde e le bande si allargano in 700 ms. Perché: progresso e punti di perdita leggibili prima delle cifre.
- **Dato vero (scelta A, V4a, 5 h).** Il backend dice per ogni candidatura inviata dove si è fermata. **Non è un campo
  solo calcolato a costo zero:** `outcome()` sta in `backend/searchjob/insights/metrics.py` e conosce solo
  replied/positive/interview/counted. Il calcolo nuovo, `stop_of(session, app, now) -> Stop | None`, va **in quello
  stesso file**, riusando `WAIT_DAYS` (30), `REPLY_STATUS`, `POSITIVE_STATUS`. Stati veri delle candidature (verificati
  nel codice, 08/12/2026): `inviata`, `risposta`, `colloquio`, `rifiutata`, `offerta`, `ritirata`; eventi
  `ApplicationEvent.kind` `risposta_<categoria>` (`colloquio`, `rifiuto`, `documenti`, `altro`; `risposta_conferma`
  escluso); `Application.interview_at`, `status_manual`, `sent_at`; scadenza dell'annuncio in `Job.expires_at`.
  Contratto: `InsightFunnel` (`api/routes/insights.py`) guadagna `fermate: list[InsightStop]`,
  `InsightStop { fase: "inviata" | "risposta" | "colloquio"; esito: "rifiutata" | "ritirata" | "scaduta" |
  "senza_risposta" | "in_attesa"; n: int }`. **Tabella di decisione** (si applica la prima riga che combacia; ogni riga ha
  un test):

  | # | Condizione | Fase | Esito |
  |---|---|---|---|
  | 1 | `status == "offerta"` | avanzata fino all'offerta | nessuna fermata |
  | 2 | `status == "ritirata"` (anche manuale) | ultima raggiunta | `ritirata` |
  | 3 | `status == "rifiutata"`, oppure (non manuale) evento `risposta_rifiuto` | ultima raggiunta | `rifiutata` |
  | 4 | colloquio: `status == "colloquio"`, `risposta_colloquio` (non manuale) o `interview_at` | `colloquio` | `in_attesa` |
  | 5 | altra risposta: `status == "risposta"` o eventi `risposta_*` (non manuale) | `risposta` | `in_attesa` |
  | 6 | nessuna risposta e `Job.expires_at` passata | `inviata` | `scaduta` |
  | 7 | nessuna risposta e da `WAIT_DAYS` giorni o più | `inviata` | `senza_risposta` |
  | 8 | nessuna risposta, meno di `WAIT_DAYS` giorni | `inviata` | `in_attesa` |

  Precedenza: **stato manuale > offerta > ritirata > rifiutata > colloquio > altra risposta > scaduta > senza risposta >
  in attesa**. Con `status_manual` contano solo `status` e `interview_at` (come in `outcome()`); gli eventi si ignorano.
  La «ultima fase raggiunta» è `colloquio` se c'è stato un colloquio (riga 4 o `interview_at`), `risposta` se c'è stata
  una risposta, altrimenti `inviata`. Invariante testata: somma delle `n` + candidature della riga 1 = `inviate`.
  Nessuna migrazione. Test di contratto in `backend/tests/`: una per riga della tabella, più rifiutata-e-scaduta
  (vince rifiutata), colloquio senza seguito (resta in attesa), ritirata dopo colloquio (fase colloquio), manuale che
  contraddice gli eventi, profilo vuoto → lista vuota. Il grafico non chiama «perdita» ciò che è `in_attesa`: le
  bande grigie sono rifiutata, ritirata, scaduta, senza risposta; «in attesa» ha una banda tratteggiata.
- Dove: `Dashboard/Funnel.tsx` (nuovo `Dashboard/FlowChart.tsx`: bande in SVG, puntini su canvas, caricato con `import()`).
- Contratto: `FlowChart({ funnel: Funnel, highlight?: "colloqui" })`. Dati: `inviate`, `risposte`, `colloqui`,
  `offerte`, `fermate`.
- **Prima versione senza canvas** (V4b, 5 h): bande SVG e tabella; i puntini (V4c, 6 h) si aggiungono dopo.
- Ridotte e spente: bande ferme, niente puntini. Accessibilità: tabella nascosta con gli stessi numeri e gli esiti.
- Test: unità del calcolo delle bande (valori vuoti, zero, offerte > colloqui non valido → bande a zero, `fermate`
  assenti); E2E spento: etichette, numeri ed esiti; E2E piene: `getAnimations()` sulle bande ha la durata di 700 ms alla
  risposta positiva e i puntini girano (canvas montato); E2E ridotte: bande ferme; fps con il grafico in vista per 3 s.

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
verde) si spostano in circa 30 s; barra in alto, finestre e avvisi in vetro smerigliato (finto sulle barre e sugli avvisi, vero sui dialoghi: 3.4). Perché: profondità e
livelli leggibili; il movimento è troppo lento per distrarre.
- Dove: `__root.tsx` (`Common/Aura.tsx`), `ui/dialog`, `AppToaster.tsx`, `StatusBar.tsx`; token `--glass`.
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
- Dove: `Common/FirstRun.tsx` (montato in `__root.tsx` solo se la chiave manca), `Common/Logo.tsx`. Contratto:
  `lib/firstRun.ts`: `shouldPlay(userId): boolean`, `markDone(userId)`; `markDone` si chiama anche se si salta.
- **Non è un overlay a pagina intera e non ritarda il primo contenuto:** il segno si costruisce inline nella barra
  laterale mentre la pagina si carica (dopo il caricamento dei font, per evitare sfarfallio); nessuna scintilla, quindi
  non è uno dei 4 momenti.
- Stati vuoti e transizione di pagina: gli stati vuoti usano l'ingresso `rise` esistente (token `--d-enter`) con il
  segno in `idle`; la transizione di pagina resta quella di `lib/pageTransition.ts` (invariata, con rilevamento della
  funzione e cambio secco dove manca).
- Test: unità `shouldPlay`/`markDone` (archivio che lancia → non parte); E2E spento: segno finito subito e chiave
  salvata; E2E piene: le tacche hanno animazioni scaglionate e `Esc` le ferma; seconda apertura: non parte.

### 4.2 Dopo

**D1. Mappa: onde dagli annunci nuovi** (4 h, medio). Le puntine nuove cadono al loro posto e mandano tre onde
concentriche una volta. Dove: `Jobs/JobsMap.tsx`, canvas sopra Leaflet, sincronizzato con zoom, spostamento e
gruppi di `leaflet.markercluster`. Ridotte e spente: puntine ferme, le nuove più chiare. Test: unità posizione
delle onde dopo uno zoom; E2E spento.

**D2. Suoni discreti** (3 h, basso). Vedi §7; ha una tappa sua (V7).

**D3. Dall'elenco al dettaglio** — **rinviata finché non serve davvero** (era 4 h). Le View Transitions non sono
ovunque (Firefox) e durante una transizione i clic non arrivano. Se si riprende: rilevamento della funzione e fallback
a cambio secco, solo sotto 900 px, `lib/pageTransition.ts` invariato sopra.

**D4. Lettera e CV che si scrivono** (3 h, basso, proposta in attesa del capo, non nei totali). Quando l'AI scrive la
lettera o il CV, le parole compaiono in streaming con `LiveText`. Motivo: avanzamento. Dove: `Phases.tsx` e l'editor.

Restano idee minori non pianificate: scheletri di attesa con dissolvenza, spunte e interruttori (in parte esistono).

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
| codice dell'anteprima v2 | artefatto in cima | scritto per SearchJob | molla, particelle, flussi, trasformazione del grafico, suoni |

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
  dall'aura e da E13 bloccati senza scelta esplicita e dall'interruttore sempre a portata.
- **Limite noto:** `firstOfDay`, `eventId` delle feste e `primo-avvio` stanno in `localStorage`, quindi per browser: lo
  stesso utente su un altro PC o profilo rivede il primo avvio e può rivedere una festa.
- **Animatori fuori da `animate()`:** Leaflet, markercluster, `tw-animate-css`, `pageTransition` seguono i modi (3.1).
- **Test fragili:** gli E2E esistenti girano con `data-motion="spente"` (fixture comune), così nessuno aspetta
  un'animazione; `scripts/e2e-schemi.sh` resta verde.

## 9. Tappe

Una PR per tappa. Ore riviste dopo due critici (E6 ed E7 circa raddoppiate, V4a e V6 rifatte): margine del 20 %, del 30 %
sulle tappe grafiche (V4c e V6). Le ore comprendono i test dei tre modi, la CI e le ripetizioni piccole.

**File condivisi: li prepara tutti V0 e le altre tappe non li toccano.**
- `index.css`: V0 importa una sola volta un file CSS per tappa, vuoto (`styles/vivo-v1.css` … `vivo-v6.css`); ogni tappa
  scrive solo nel proprio.
- `__root.tsx`: V0 monta un solo componente `Common/VivoLayers.tsx` (celebrazione, aura e primo avvio, questi due
  pigri); V3 e V6 modificano `VivoLayers.tsx`, non `__root.tsx`.
- `tests/config.ts`: V0 aggiunge le fixture `motionOff` e `motionFull`; le altre tappe aggiungono le proprie in
  `tests/vivo-<tappa>.ts`.
- `lib/activity.ts` e `lib/celebrate.ts`: contratto fissato da V0; V1 e V3 li usano senza modificarli.

| Tappa | Effetti | File che tocca | Ore |
|---|---|---|---|
| V0 Base | §3, 3.5–3.7, `motionGuard`, `celebrate` (coda), `activity` (con lo stub di `Logo`), `LiveText`, `Busy`, fixture, animatori esterni, misura del blur e del JS di partenza, `misure.sh` (anche `fps`) | `lib/motion.ts`, `animate.ts`, `celebrate.ts`, `activity.ts`, `motionGuard.ts`, `canvasLayer.ts`, `Common/CelebrationLayer.tsx`, `Common/LiveText.tsx`, `Common/Busy.tsx`, `Common/VivoLayers.tsx`, `Common/Logo.tsx` (solo lo stub `data-st`), `tokens.css`, `index.css`, `styles/vivo-v*.css`, `__root.tsx`, `Settings/GeneralSection.tsx`, `fields/generale.ts`, `lib/pageTransition.ts`, `Jobs/JobsMap.tsx` (solo opzioni Leaflet), `tests/config.ts`, `scripts/misure.sh` | 9 |
| V1 Ricerca | E1, micro-testi della ricerca e dell'indagine | `Jobs/SearchStatus.tsx`, `SearchDetails.tsx`, `useSearchRun.ts`, `Jobs/Inquiry/*`, `styles/vivo-v1.css`, `tests/vivo-v1.ts` | 6 |
| V2 Elenco e voto | E2, E3 | `Jobs/JobsView.tsx`, `JobRow.tsx`, `Vote/*`, `styles/vivo-v2.css`, `tests/vivo-v2.ts` | 6 |
| V3 Segno, festa, primo avvio | E4, E5, E13 | `Common/Logo.tsx`, `Common/FirstRun.tsx`, `lib/firstRun.ts`, `Common/VivoLayers.tsx`, `Sidebar/*`, `Common/GlobalProgress.tsx`, `Applications/Board.tsx`, `ApplicationDetail.tsx`, `useAppEvents.ts`, `styles/vivo-v3.css`, `tests/vivo-v3.ts` | 9 |
| V4a Dato dei flussi | E6, solo backend (scelta A) | `backend/searchjob/insights/metrics.py`, `api/routes/insights.py`, `backend/tests/*`, `frontend/src/api/*` | 5 |
| V4b Flussi, bande | E6, SVG e tabella | `Dashboard/Funnel.tsx`, `Dashboard/FlowChart.tsx`, `styles/vivo-v4.css`, `tests/vivo-v4.ts` | 5 |
| V4c Flussi, puntini | E6, canvas | `Dashboard/FlowChart.tsx`, `Dashboard/FlowDots.ts` | 6 |
| V5a Andamento, base | E7 (viste senza animazione), E8 | `Dashboard/Trend.tsx`, `Dashboard/Totals.tsx`, `Common/CountUp.tsx`, `styles/vivo-v5.css`, `tests/vivo-v5.ts` | 5 |
| V5b Andamento, trasformazione | E7 animato | `Dashboard/Trend.tsx`, `Dashboard/trendGeometry.ts` | 7 |
| V6 Superfici | E10, E11, E12 e fps in CI | `components/Box`, `Common/Aura.tsx`, `Common/VivoLayers.tsx`, `ui/dialog`, `AppToaster.tsx`, `StatusBar.tsx`, `Dashboard/Agenda.tsx`, `Jobs/saveUndo.ts`, `Settings/GeneralSection.tsx`, `styles/vivo-v6.css`, `tests/vivo-v6.ts` | 13 |
| V7 Mappa e suoni | D1, D2 | `Jobs/JobsMap.tsx`, `lib/sound.ts`, `Settings/GeneralSection.tsx`, `styles/vivo-v7.css`, `tests/vivo-v7.ts` | 7 |

**Somma Subito (V0–V6): 9 + 6 + 6 + 9 + 5 + 5 + 6 + 5 + 7 + 13 = 71 h; con il margine (20 % su 52 h, 30 % su V4c e V6) fa
87 h.** Dopo (V7, D1 4 h + D2 3 h): 7 h, con il 20 % 8,5 h. **Totale con V7: circa 95,5 h.** Intervallo realistico del
Subito: 75–95 h. D3 è rinviata, D4 è una proposta senza ore nei totali. Prima del critico la stima era 39,5 h.

**Ordine e dipendenze.** V0 va per prima, da sola. Poi **V1, V2, V3, V4a e V5a in parallelo**: i file propri sono
disgiunti (tabella sopra). V4b dopo V4a (usa il tipo nuovo), V4c dopo V4b (stesso file), V5b dopo V5a (stesso file).
V6 dopo V0 e V3 (usa `Logo` e `VivoLayers.tsx`). V7 dopo V6 (stessi `GeneralSection.tsx` e `JobsMap.tsx` già toccati
da V0).

## 10. Test

- **TDD:** prima il test, poi il codice. Unità con `bun test` in `frontend/tests/unit/` (`movimento-*.test.ts`):
  modi e avviso di sistema, `animate()` con i tre modi, `flip`, `spring`, `firstOfDay`, priorità e timeout di
  `activity`, coda delle feste, `motionGuard`, `canvasLayer`, geometrie pure (`trendGeometry`, bande dei flussi),
  conto alla rovescia. Un test di contratto backend per `fermate` (E6).
- **E2E per modo, per ogni effetto:** tre casi con la fixture giusta.
  - **«Piene»** (`motionFull`): l'animazione parte. Si legge `getAnimations()` sull'elemento e si controllano la
    proprietà (`transform`, `opacity`) e la durata attesa, **senza aspettarne la fine**. Gli scheletri di attesa e gli
    elementi disabilitati (opacità voluta) si escludono con `data-skeleton` e `aria-disabled`.
  - **«Ridotte»**: le animazioni presenti sono solo `opacity` con durate ≤ 160 ms; nessun `transform`.
  - **«Spente»** (`motionOff`): `getAnimations()` vuoto e stato finale subito (numeri, posizioni, testi, `data-st`,
    `data-glow`).
  - Uno spec generale «piene» controlla anche che nulla resti a metà (nessun elemento con `opacity` < 1 dopo 2 s, fuori
    da scheletri, disabilitati e momenti di festa).
  - Animatori esterni (3.1): l'E2E apre mappa e dialogo nei tre modi.
- **60 fps:** vedi 3.4: obiettivo p95 ≤ 16,7 ms con CPU 4x, misurato in locale con `scripts/misure.sh fps` (mediana di
  5 giri) e nella scheda manuale su un PC vecchio; in CI solo avviso con metrica relativa (≤ 1,5). Diventa bloccante
  nella PR di V6 se le ultime 10 esecuzioni su `main` hanno tutte rapporto ≤ 1,3; altrimenti resta avviso.
- **Primo avvio vero:** un E2E **senza fixture** (profilo nuovo, `localStorage` vuoto) verifica che il modo sia
  «piene» e che `readMotion` legga la chiave; un altro con `localStorage` precompilato (`ridotte`, `spente`) verifica
  che l'app la rispetti. Le fixture `motionOff`/`motionFull` scrivono la chiave in `localStorage` (non solo
  `data-motion`) prima del caricamento, così il test passa dal codice reale.
- **Controllo visivo:** a fine tappa, schermate a 390 e 1280 px con i tre modi, confrontate con l'anteprima v2.
- I test non usano provider reali né suoni veri (`AudioContext` e canvas finti).

## 11. Scelte del capo (08/12/2026)

Decise dopo il critico (6,5) e applicate in tutta la spec:
- **A. Dettaglio vero (decisa).** Il backend fornisce per ogni candidatura dove si è fermata (rifiutata, scaduta,
  senza risposta, in attesa); le perdite non si calcolano per differenza. Contratto in E6, tappa V4a, circa 5 h (logica in `insights/metrics.py`, tabella di decisione in E6).
- **B. Al primo avvio sempre «piene» (decisa),** finché il capo non cambia l'impostazione (`MOTION_DEFAULT`).
  `prefers-reduced-motion` resta solo come avviso una tantum e come blocco di wow, aura e festa a tutto schermo senza
  scelta esplicita (3.1).
- **C. Inclinazione 3D solo con il mouse (decisa).** Sul telefono nessuna inclinazione (E10).
