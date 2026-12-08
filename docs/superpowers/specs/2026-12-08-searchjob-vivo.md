# SearchJob vivo: animazioni ed effetti — Specifica

Data: 08/12/2026. Stato: **bozza, da approvare**. Anteprima approvata (v2): https://claude.ai/artifact/EysKLwYVM2vHen445tWJEL.
Ricerca con le fonti: `docs/riuso/2026-12-08-searchjob-vivo.md`. Grafica: `docs/design/guida-stile.md` (variante F) e
`frontend/src/styles/tokens.css`. Regole: `AGENTS.md`. Solo frontend: nessun cambiamento al backend né alle API.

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

## 3. Base comune (tappa V0)

### 3.1 Modo del movimento
- `frontend/src/lib/motion.ts`, sul modello di `lib/textSize.ts`: `MotionMode = "piene" | "ridotte" | "spente"`,
  `readMotion(userId)`, `saveMotion(userId, mode)`, `applyMotion(mode)`. Chiave `searchjob:movimento:<utente>` in
  `localStorage`; se manca o non si legge, il modo segue il sistema: `prefers-reduced-motion: reduce` → «ridotte»,
  altrimenti «piene». Il modo va in `document.documentElement.dataset.motion`.
- Interruttore «Animazioni: Piene / Ridotte / Spente» in Impostazioni → Generale (`GeneralSection.tsx`, campo in
  `fields/generale.ts`), accanto a «Dimensione del testo». Sotto: «Di partenza segue l'impostazione del sistema».
- Se cambia la preferenza del sistema e l'utente non ha scelto, il modo si aggiorna (`matchMedia(...).onchange`).
- La regola globale di `index.css` per `prefers-reduced-motion` diventa `html[data-motion=spente]` (tutto a 0,01 ms)
  più `html[data-motion=ridotte]` (vedi 3.3). Così l'utente può tenere le animazioni anche con la preferenza del sistema.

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
- `backdrop-filter` solo su superfici ferme (barra in alto, finestre, avvisi), mai sopra contenuti che si muovono di
  continuo; con `pointer: coarse` sotto 900 px il vetro diventa una superficie piena al 92 %.
- Niente animazioni su `filter` o su elementi con `mix-blend-mode`. Massimo 12 elementi in animazione insieme
  nelle liste (gli altri entrano senza movimento).
- Le durate oltre 400 ms solo per premi, grafici e sfondo.

## 4. Gli effetti

Formato per ogni effetto: dove va, contratto, durata, «ridotte» / «spente», test. «E2E spento» = lo spec E2E apre la
pagina con `data-motion="spente"` (fixture `motionOff` in `frontend/tests/config.ts`) e verifica lo stato finale.

### 4.1 Subito

**E1. Ricerca viva con il segno che cerca** (5 h, rischio basso). Le fonti si accendono mentre vengono lette (barra
sottile color sabbia), il contatore «raccolti» sale, gli annunci entrano al loro posto per voto, il micro-testo
racconta («LinkedIn: 12 letti, 2 adatti»). Alla **prima ricerca finita del giorno** (giorno locale) una festa breve
dal pulsante «Cerca ora» e l'avviso «Prima ricerca di oggi: 6 annunci nuovi». Perché: avanzamento; il premio solo
una volta al giorno resta un premio.
- Dove: `Jobs/SearchStatus.tsx`, `Jobs/SearchDetails.tsx`, `Jobs/useSearchRun.ts`.
- Contratto: `useSearchRun` espone già lo stato; si aggiunge `onFinished(summary: {collected, pertinent, best})`.
  La festa la decide `lib/celebrate.ts`: `firstOfDay(key: "ricerca"): boolean` (data in `localStorage`).
  Il segno riceve lo stato con `setActivity("search" | "idle")` (3.5).
- Durate: barra di fonte pari alla lettura reale; contatore 500 ms; festa 1000 ms.
- Ridotte: fonti e numeri cambiano senza movimento, niente particelle, alone in dissolvenza. Spente: niente festa.
- Test: unità `firstOfDay` (stesso giorno, giorno dopo, archivio che lancia); E2E spento: fine ricerca con provider
  finto → contatori finali, avviso presente una sola volta nello stesso giorno.

**E2. Le righe si fanno posto** (3 h, medio). Un annuncio nuovo entra nella sua posizione: le righe sotto scivolano
(FLIP), quella nuova si schiarisce un attimo con «nuovo». Perché: guida l'occhio sul cambiamento.
- Dove: elenco di `Jobs/JobsView.tsx` e `JobRow.tsx`. Contratto: `flip()` di 3.2; `JobRow` prop `isNew?: boolean`.
- Durata 260 ms; massimo 12 righe animate. Ridotte: solo dissolvenza della nuova. Spente: niente.
- Rischio: liste virtualizzate o ordinamento che cambia sotto il dito; il FLIP si salta se l'utente sta scorrendo.
- Test: unità `flip` con elementi finti (calcolo dello spostamento); E2E spento: riga nuova al posto giusto.

**E3. Voto 9–10 che si illumina** (2 h, basso). Al primo ingresso tacche accese una a una e lancetta che ruota fino
al voto. Solo per 9 e 10 una luce calda dietro il quadrante; il 10 chiude con il doppio anello e poche scintille.
Perché: gerarchia; da 8 in giù nessuna luce, così la luce è un segnale.
- Dove: `Vote/Quadrant.tsx` (prop `animate?: "enter" | false`, `glow?: boolean` calcolato da `vote >= 9`).
  Nell'elenco solo sulle righe nuove; nel dettaglio sempre al primo ingresso.
- Durate: lancetta 520 ms `--ease-pop`, tacche 42 ms l'una, alone 800 ms. Ridotte: alone fisso senza movimento.
  Spente: quadrante finale, alone fisso per 9–10.
- Test: unità `glow` per 8/9/10 e voto vuoto; E2E spento: quadrante con `data-glow` solo su 9–10.

**E4. Il segno di SearchJob** (3 h, basso). Segno geometrico, metà lente e metà quadrante (10 tacche, nucleo, punto
arancio). Stati: `idle` respira (4,8 s), `think` tre punti che girano (AI al lavoro), `search` una luce che lo
scorre come un radar, `party` raggi verdi e alone (1,6 s, poi `idle`). Perché: personalità e stato dell'app con la
coda dell'occhio. Mai una mascotte.
- Dove: `Common/Logo.tsx` (variante `icon` diventa il segno animato), barra laterale, avvisi di festa.
- Contratto: `lib/activity.ts` con `setActivity(state, source)` e `useActivity()`; `think` lo impostano
  `GlobalProgress` e le attività AI, `search` la ricerca, `party` `celebrate()`. Più fonti insieme: vince
  `party` > `search` > `think` > `idle`.
- Ridotte e spente: niente movimento; lo stato si vede ancora (punti fermi, luce ferma, raggi fermi per 1,6 s).
- Test: unità della priorità degli stati; E2E spento: `data-st` sul segno durante una ricerca finta.

**E5. Il colloquio arriva: festa con luce** (3 h, basso). Quando una candidatura passa a «colloquio» o arriva una
risposta positiva: spunta che si gonfia, alone verde, frammenti geometrici che saltano e ricadono, data del
colloquio che sale; il segno festeggia. Perché: premia il risultato più importante.
- Dove: `Applications/Board.tsx`, `ApplicationDetail.tsx`, `useAppEvents.ts`. La scheda vola nella colonna nuova
  con la molla (`flip` + `spring`), le altre si ricompattano.
- Contratto: `lib/celebrate.ts`: `celebrate(origin: DOMRect | {x,y}, kind: "ok" | "acc")`, un canvas unico a
  tutto schermo (`Common/CelebrationLayer.tsx` montato in `__root.tsx`), 70 particelle al massimo, si ferma da solo.
- Durate: molla circa 550 ms, festa 1000 ms. Ridotte: alone in dissolvenza, niente particelle né molla.
  Spente: niente.
- Test: unità `celebrate` con canvas finto (nessuna particella con «ridotte» e «spente»); E2E spento: scheda nella
  colonna «Colloquio» e testo della data; fps (3.4) durante la festa.

**E6. Flussi vivi delle candidature** (6 h, medio). L'imbuto diventa un diagramma a flussi: inviate → risposte →
colloqui → offerte, con le perdite in grigio. Puntini scorrono lungo le bande in proporzione ai numeri, solo mentre
il grafico è in vista; una risposta positiva manda un'ondata verde e le bande si allargano in 700 ms.
Perché: progresso e punti di perdita leggibili prima delle cifre.
- Dove: `Dashboard/Funnel.tsx` (nuovo `Dashboard/FlowChart.tsx`: bande in SVG, puntini su canvas).
- Contratto: `FlowChart({ funnel: Funnel, highlight?: "colloqui" })`. I dati sono quelli di oggi (`inviate`,
  `risposte`, `colloqui`, `offerte`): le perdite si calcolano per differenza e si chiamano «senza seguito»
  (vedi scelta aperta A).
- Ridotte e spente: bande ferme, niente puntini. Accessibilità: tabella nascosta con gli stessi numeri.
- Test: unità del calcolo delle bande (valori vuoti, zero, offerte > colloqui non valido → bande a zero);
  E2E spento: etichette e numeri; fps con il grafico in vista per 3 s.

**E7. Il grafico che si trasforma** (5 h, medio). Gli stessi segni passano da barre giornaliere a pile settimanali a
punti su una linea: ogni giorno vola dentro la sua settimana. Perché: continuità del dato tra giorno, settimana e
tendenza.
- Dove: `Dashboard/Trend.tsx` (oggi tre linee SVG); selettore «Giorni / Settimane / Linea» nella testata.
- Contratto: `Trend({ days, view?, onViewChange? })`; una funzione pura `trendGeometry(days, view, w, h)` che
  restituisce per ogni giorno `[x, y, larghezza, altezza]`; i segni sono `div` con `transform` e scala.
- Durata `--d-data` 640 ms, ritardo a cascata fino a 300 ms. Ridotte: dissolvenza del grafico. Spente: cambio secco.
- Test: unità `trendGeometry` (somme delle pile = totali, nessun valore negativo, giorni mancanti = 0);
  E2E spento: totali delle settimane visibili con «Settimane».

**E8. Numeri chiave con profondità** (2 h, basso). I numeri di `Totals` hanno uno spessore (ombre a gradini, nessun
gradiente sul testo), salgono quando entrano in vista e la variazione su due settimane pulsa una volta.
Perché: gerarchia senza ingrandirli.
- Dove: `Dashboard/Totals.tsx` e `index.css` (classe `.num-depth`). Contratto: `CountUp` con `startOnView?: boolean`.
- Ridotte e spente: numero finale subito. Test: unità `startOnView`; E2E spento: valori finali.

**E9. Micro-testi vivi** (1,5 h, basso). Una riga dice cosa fa l'app e cambia scorrendo in verticale: «Sto leggendo
Glassdoor…», «Trovati 3 annunci da 9». Usata da ricerca, indagine online, lettera e CV. Perché: avanzamento con
parole vere.
- Dove: nuovo `Common/LiveText.tsx` (`text: string`, `aria-live="polite"`), in `SearchStatus`, `Jobs/Inquiry/*`,
  `Phases.tsx`. Durata 280 ms; il testo vecchio si toglie con un `setTimeout`, mai con `finished`.
- Ridotte: dissolvenza. Spente: cambio secco. Test: unità (un solo testo nel DOM dopo 300 ms, annuncio per lettori
  di schermo una volta sola); E2E spento: testo finale dell'indagine finta.

**E10. Profondità e luce sui riquadri** (3 h, medio). I riquadri di pagina (`Box`) si inclinano di al massimo 6–7°
verso il puntatore, una luce morbida li segue su bordo e superficie, i contenuti stanno su piani diversi
(`translateZ`). Sul telefono: inclinazione leggera al tocco. Perché: gerarchia fisica; il riquadro sotto il dito
si stacca. Solo con mouse o tocco, mai da solo.
- Dove: `components/Box` (prop `tilt?: boolean`, attivo di default solo su riquadri cliccabili) e un hook
  `useTilt(ref)`. Luce = due `div` con gradiente radiale spostati con `transform`, ritagliati dal riquadro.
- Ridotte e spente: niente inclinazione né luce. Esclusi: finestre, tabelle, campi.
- Test: unità `useTilt` (angolo massimo, reset all'uscita); controllo visivo; fps durante il movimento del mouse.

**E11. Sfondo che respira e vetro** (2 h, medio). Dietro l'app tre macchie di colore molto tenui (sabbia, ghiaccio,
verde) si spostano in circa 30 s; barra in alto, finestre e avvisi in vetro smerigliato. Perché: profondità e
livelli leggibili; il movimento è troppo lento per distrarre.
- Dove: `__root.tsx` (`Common/Aura.tsx`), `ui/dialog`, `AppToaster.tsx`, `StatusBar.tsx`; token `--glass`.
- Ridotte: sfondo fermo, vetro resta. Spente: sfondo fermo. Pausa con `document.hidden`.
- Test: E2E spento: nessuna animazione attiva su `.aura` (`getAnimations()` vuoto); controllo visivo.

**E12. Scadenze e «Annulla» col tempo** (2 h, basso). «Scade tra 2 giorni» pulsa una volta al primo ingresso (non a
ogni visita: `sessionStorage`). L'avviso «Annuncio scartato · Annulla» mostra il tempo con una barra che si
svuota; con «ridotte» e «spente» un conto alla rovescia in secondi. Perché: urgenza senza allarme; un tempo che conta.
- Dove: `Dashboard/Agenda.tsx`, `Obligations/*`, `Jobs/saveUndo.ts`, `AppToaster.tsx`.
- Test: unità del conto alla rovescia; E2E spento: testo «5 s» e ripristino con «Annulla».

### 4.2 Dopo

**D1. Mappa: onde dagli annunci nuovi** (3 h, medio). Le puntine nuove cadono al loro posto e mandano tre onde
concentriche una volta. Dove: `Jobs/JobsMap.tsx`, canvas sopra Leaflet, sincronizzato con zoom, spostamento e
gruppi di `leaflet.markercluster`. Ridotte e spente: puntine ferme, le nuove più chiare. Test: unità posizione
delle onde dopo uno zoom; E2E spento.

**D2. Suoni discreti** (2 h, basso). Vedi §7.

**D3. Dall'elenco al dettaglio** (4 h, medio). Sul telefono e sotto 900 px la riga si allarga nel dettaglio con le
View Transitions (`view-transition-name` sulla riga scelta). Sopra 900 px elenco e dettaglio restano affiancati e
`lib/pageTransition.ts` continua a non animare i cambi di parametri (durante una transizione i clic non arrivano).
Test: E2E spento sotto 900 px.

Restano idee minori non pianificate: scheletri di attesa con dissolvenza, spunte e interruttori (in parte esistono).

## 5. Modifiche a `docs/design/guida-stile.md` (incluse in questa PR)

| Oggi | Diventa |
|---|---|
| «Niente sfondi animati, particelle, parallasse, gradienti in movimento.» | Sfondo animato solo come «aura» lentissima (≥ 24 s) e ferma con «ridotte»; particelle solo nei 4 momenti; parallasse solo come inclinazione al puntatore o al tocco. |
| «Niente gradienti di colore (solo anello e shimmer), niente bagliori o `blur`.» | Gradienti radiali ammessi per aura, alone del premio e luce del puntatore; `backdrop-filter` solo per il vetro; bagliori solo nei 4 momenti. Il resto della regola resta. |
| «Arancio = lancetta, un solo uso.» | Invariata; in più la luce calda del voto 9–10 usa `--acc`, perché illumina la lancetta. |
| Elenco delle durate (direzione A). | Token di §3.3; premi fino a 1000 ms; ogni animazione passa da `lib/animate.ts`. |
| «Con `prefers-reduced-motion` tutto a 0,01 ms.» | Tre modi (§3.1); il sistema decide solo il modo di partenza. |

I 4 momenti importanti, unico elenco: risposta positiva, colloquio, prima ricerca del giorno, voto 9–10.
Aggiungerne uno richiede un ok del capo.

## 6. Riuso

| Pezzo | Dove | Licenza | Uso |
|---|---|---|---|
| `useCountUp`, `formatCount` | `Common/CountUp.tsx` | progetto (AGPL-3.0) | numeri chiave, contatori |
| keyframe `fade-in`, `rise`, `list-in`, `bar-fill`, `check-pop`, `shimmer`, `pulse-dot`, `drawer` | `index.css` | progetto | restano; passano ai token |
| passaggio di pagina | `lib/pageTransition.ts` | progetto | invariato; D3 lo estende |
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

## 8. Rischi e limiti

- **Batteria e calore:** canvas e aura si fermano fuori vista e con la scheda nascosta; nessun ciclo sempre acceso.
- **Telefono:** vetro pieno su `pointer: coarse` sotto 900 px; inclinazione col giroscopio esclusa (su iOS chiede un
  permesso, e il lavoro mobile è sospeso dal 03/12/2026); niente festa se `navigator.connection.saveData`.
- **Accessibilità:** tre modi; nessun lampeggio sopra 3 volte al secondo (WCAG 2.3.1); i testi vivi con
  `aria-live="polite"` e senza ripetizioni; il diagramma a flussi ha la sua tabella; il fuoco non si sposta per
  un'animazione.
- **Distrazione:** un solo premio per momento, la festa della ricerca una volta al giorno; niente animazioni sulle
  azioni da tastiera ripetute (palette, scorciatoie, filtri).
- **Test fragili:** gli E2E esistenti girano con `data-motion="spente"` (fixture comune), così nessuno aspetta
  un'animazione; `scripts/e2e-schemi.sh` resta verde.

## 9. Tappe

Una PR per tappa. V0 va per prima; poi V1–V6 in parallelo su file disgiunti. Totale Subito **39,5 h**.

| Tappa | Effetti | File principali | Ore |
|---|---|---|---|
| V0 Base | §3, `celebrate`, `activity`, `LiveText`, fixture `motionOff` | `lib/motion.ts`, `lib/animate.ts`, `lib/celebrate.ts`, `lib/activity.ts`, `Common/CelebrationLayer.tsx`, `Common/LiveText.tsx`, `tokens.css`, `index.css`, `Settings/GeneralSection.tsx`, `tests/config.ts` | 5 |
| V1 Ricerca | E1, micro-testi della ricerca e dell'indagine | `Jobs/SearchStatus.tsx`, `SearchDetails.tsx`, `useSearchRun.ts`, `Jobs/Inquiry/*` | 5 |
| V2 Elenco e voto | E2, E3 | `Jobs/JobsView.tsx`, `JobRow.tsx`, `Vote/*` | 5 |
| V3 Segno e festa | E4, E5 | `Common/Logo.tsx`, `Sidebar/*`, `Common/GlobalProgress.tsx`, `Applications/Board.tsx`, `ApplicationDetail.tsx`, `useAppEvents.ts` | 4,5 |
| V4 Flussi | E6 | `Dashboard/Funnel.tsx`, `Dashboard/FlowChart.tsx` | 6 |
| V5 Andamento | E7, E8 | `Dashboard/Trend.tsx`, `Dashboard/Totals.tsx` | 7 |
| V6 Superfici | E10, E11, E12 | `components/Box`, `Common/Aura.tsx`, `__root.tsx`, `ui/dialog`, `AppToaster.tsx`, `StatusBar.tsx`, `Dashboard/Agenda.tsx`, `Jobs/saveUndo.ts` | 7 |

Nota sulle ore: in V0 entrano 2 h di base, 1,5 h di `celebrate` e canvas (tolte da E5, che in V3 vale 1,5 h) e 1,5 h di `LiveText` (E9).
Somma: 5 + 5 + 5 + 4,5 + 6 + 7 + 7 = 39,5 h. Dopo: D1 3 h, D2 2 h, D3 4 h (9 h), in una tappa V7 o tre piccole.
`__root.tsx` lo toccano V0 (`CelebrationLayer`) e V6 (`Aura`): V6 parte dopo l'unione di V0, quindi nessun conflitto.
Chi tocca `index.css` dopo V0 aggiunge solo classi nuove in fondo, in un blocco con il nome della tappa.

## 10. Test

- **TDD:** prima il test, poi il codice. Unità con `bun test` in `frontend/tests/unit/` (`movimento-*.test.ts`):
  modi e preferenza di sistema, `animate()` con i tre modi, `flip`, `spring`, `firstOfDay`, priorità di `activity`,
  geometrie pure (`trendGeometry`, bande dei flussi), conto alla rovescia.
- **E2E:** un caso per ogni effetto con `data-motion="spente"` che verifica lo stato finale (numeri, posizioni,
  testi, attributi `data-st` e `data-glow`). Uno spec in più apre l'app con «piene» e controlla che nulla resti a
  metà (nessun elemento con `opacity` < 1 dopo 2 s fuori dai momenti di festa).
- **60 fps:** `frontend/tests/movimento-fps.spec.ts` misura i fotogrammi con `requestAnimationFrame` durante E5,
  E6 ed E10 (Chromium in CI); soglia: 95° percentile sotto 20 ms. Non blocca la CI nelle prime due tappe, poi sì.
- **Controllo visivo:** a fine tappa, schermate a 390 e 1280 px con i tre modi, confrontate con l'anteprima v2.
- I test non usano provider reali né suoni veri (`AudioContext` e canvas finti).

## 11. Scelte aperte per il capo

- **A. Perdite nel diagramma a flussi:** (consigliata) calcolarle per differenza e chiamarle «senza seguito», senza
  toccare il backend; oppure aggiungere al backend il dettaglio «rifiutate / in corso» (+2 h, tocca le API).
- **B. Modo di partenza delle animazioni:** (consigliata) seguire «riduci movimento» del sistema; oppure sempre
  «piene» finché l'utente non sceglie.
- **C. Inclinazione al tocco sul telefono:** (consigliata) leggera, al 60 % di quella del mouse; oppure solo con il
  mouse.
