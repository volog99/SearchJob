# Piano: SearchJob vivo (08/12/2026)

> **Per gli agenti:** una tappa = un subagent `esecutore-tappa` in un worktree (`superpowers:subagent-driven-development`,
> TDD). L'esecutore legge la sezione «La tua tappa» qui, le sezioni di spec citate e «Vincoli». I passi sono sempre
> gli stessi: test rosso → codice minimo → verde sul solo file → lint → commit → push a fine giro → PR.

**Obiettivo:** rendere l'app viva con gli effetti della spec, ognuno con un motivo e tre comportamenti
(«piene», «ridotte», «spente»).
**Architettura:** una base comune (`lib/motion`, `lib/animate`, `lib/canvasLayer`, `lib/celebrate`, `lib/activity`,
`Common/VivoLayers`) e poi un effetto per tappa che usa solo quei contratti.
**Strumenti:** CSS, Web Animations API, View Transitions, SVG, Canvas 2D, Web Audio. Nessuna dipendenza nuova.

**Spec (fonte di verità, i valori esatti stanno lì):** `docs/superpowers/specs/2026-12-08-searchjob-vivo.md`.
**Stato:** approvato da Carlo l'08/12/2026. **L'esecuzione parte dopo il collaudo.** La fase 2 parte solo dopo il parere del
capo sulla fase 1.

## Vincoli (valgono per ogni tappa)
- Modo di partenza «piene» (`MOTION_DEFAULT`, spec §3.1, scelta B); inclinazione solo con il mouse (scelta C).
- I 4 momenti di luce e festa: risposta positiva, colloquio, prima ricerca del giorno, voto 9–10. Nessun altro (§5).
- Si animano solo `transform` e `opacity` (eccezioni con nome in §3.4); al massimo 12 elementi insieme; oltre 400 ms
  solo premi, grafici, sfondo. Animazioni da script solo con `lib/animate.ts`; mai aspettare `animation.finished`.
- Preferenze nuove solo in `localStorage`, per utente; valore vuoto, sconosciuto o archivio che lancia → valore di
  partenza, senza errori (§3.1).
- Nessuna dipendenza nuova; il riuso si copia (tabella «Riuso»). Moduli pigri con `import()` come in §3.4, ≤ 20 KB
  gzip ciascuno.
- Ogni PR di effetto scrive il **test di motivo** (cambiamento, avanzamento, premio o gerarchia: quale).
- E2E: girano in «spente»; ogni effetto ha il test funzionale e un test «piene» che legge `getAnimations()` senza
  aspettare; «ridotte» è un giro per pagina in un solo spec (§10). Ogni PR scrive la durata della parte E2E più lenta
  contro `main`; oltre +4 min sommati i test «piene» passano al job delle misure.
- Niente suite né E2E in locale: in locale solo il file di test che si scrive (`bun test tests/unit/<file>`,
  `pytest <file>`) e il lint dei file toccati.
- Schermate a 390 e 1280 px nei tre modi come artefatto del job delle misure, confrontate con l'anteprima v2 (§10).
- Errori nuovi in `docs/ottimizzazione/errori-vivo-<tappa>.md`.
- Nessuno spec E2E condiviso: ogni tappa crea i **suoi** `frontend/tests/vivo-ridotte-v<n>.spec.ts` (un `describe`
  per pagina toccata) e, se ha un effetto da misurare, `frontend/tests/vivo-misure-v<n>.spec.ts` (tag `@misure`,
  3 s di fps e schermate). V0a crea anche `frontend/tests/vivo-piene.spec.ts` (giro generale di §10: nulla resta a
  metà dopo 2 s, su tutte le pagine), che nessun'altra tappa modifica.
- Misura e soglia stanno in un solo aiuto, `frontend/tests/utils/misure.ts` (V0b: p95, pagina ferma, soglia 25 ms,
  avviso o blocco); V6b cambia solo lì, quindi anche gli spec creati dopo (V7) la ereditano.
- CSS di tappa solo in `frontend/src/styles/vivo-v<n>.css`; `index.css` lo tocca solo V0a.
- Prima di partire: `gh pr list --json number,files` e riallineare i file in comune.

## Differenze tra spec e codice (verificate l'08/12/2026 su `a88191f4`)
Il piano vale su questi punti; l'esecutore li ricontrolla.

| La spec dice | Nel codice | Il piano fa |
|---|---|---|
| migrazione `0131_notifica_festa.py` | l'ultima è `0135_accensione.py` | prossimo numero libero (oggi `0136`), con `scripts/mig.sh` |
| committare `frontend/openapi.json` | è in `frontend/.gitignore` | si committa solo `frontend/src/client/*` |
| `tokens.css` | `frontend/src/styles/tokens.css` | quel percorso |
| modo applicato al documento | oggi `applyTextSize` si chiama in `routes/_layout.tsx:91` | V0a aggiunge lì la riga di `applyMotion` |
| «Animazioni» dalla palette (§3.1) | `components/Palette/CommandPalette.tsx`, assente dalla riga V0a | in V0a |
| «In corso…» su `GlobalProgress` (§3.1) | `Common/GlobalProgress.tsx`, assente dalla riga V0a | `data-busy` in V0a |
| avviso una tantum di `reduce` (§3.1) | nessun punto di montaggio in V0a | `Common/MotionNotice.tsx` in V0b |
| `firstOfDay` (E1) in `celebrate.ts`, che V1 non modifica | — | lo scrive V0b |
| festa dal pulsante «Cerca ora» (E1) | `Jobs/SearchButton.tsx`, assente dalla riga V1 | in V1 |
| E1: righe raggruppate e «N nuovi annunci» | stanno in `Jobs/JobsView.tsx`, file di V2 | **in V2 (fase 2)**: decisione per Carlo, sotto |
| «Ferma lo sfondo» nel menu del segno (§3.4) | nessun menu del segno oggi | V6a: voce nella palette e menu sul segno in `Sidebar/AppSidebar.tsx` |
| un solo `tests/vivo-misure.spec.ts` e un solo spec «ridotte» per pagina (§3.4, §10) | tappe in parallelo toccherebbero lo stesso file | un file per tappa, con la misura in `tests/utils/misure.ts` |
| `.num-depth` in `index.css` (E8) | `index.css` è di V0a | in `styles/vivo-v5.css` |

**Decisione di Carlo dell'08/12/2026 (D1): si lascia così;** l'alternativa da +3 h in V1 si ripropone al capo quando
darà il parere sulla fase 1. In fase 1 la «ricerca viva» ha fonti che si accendono, contatore, micro-testi, segno e
festa; gli annunci che **si fanno posto** nell'elenco arrivano con V2 in fase 2. Consigliato: lasciare così (le ore
della fase 1 restano 59). Alternativa: spostare in V1 raggruppamento e pulsante (+3 h, e V2 dipende da V1).

## Riuso (spec §6)
| Pezzo | Origine | Licenza | Come | Tappa |
|---|---|---|---|---|
| particelle e pulizia del canvas | `catdad/canvas-confetti` `src/confetti.js` | ISC | copiato e adattato in `lib/celebrate.ts` | V0b |
| molla come `linear()` | `jakearchibald/linear-easing-generator` `src/shared/App/useLinearSyntax.ts`, `useFullPointGeneration/processEasing.ts` | Apache-2.0 | copiato in `lib/animate.ts` | V0a |
| FLIP | `GoogleChromeLabs/ui-element-samples`, `expand-collapse` | Apache-2.0 | adattato in `flip()` | V0a |
| `useCountUp`, keyframe, `pageTransition`, `Vote/Quadrant`, Leaflet e markercluster | progetto e `src/vendor/` | AGPL-3.0, BSD-2, MIT | si estendono | V0a, V2, V5a, V7 |
| codice dell'anteprima v2 | artefatto in cima alla spec | scritto per SearchJob | flussi, grafico, suoni | V4b–V7 |

Per i primi tre: `// Adattato da <progetto>/<percorso>` in cima al file, `third_party/<progetto>/SOURCE.md` con commit
e licenza, riga in `docs/riuso/2026-12-08-searchjob-vivo.md`.

## Privacy: dato → percorsi → controllo
Nessuna tappa manda testi a un provider AI.

| Dato | Percorsi nel codice | Controllo (tappa) |
|---|---|---|
| `Notification.festa`: solo `colloquio`, `positiva` o nullo, mai testo della mail | `mail/replies.py:220-235` (`_apply`) → `notifications/service.py:55` (`notify`) → `dashboard/avvisi.py:38,98` (`Notizia`, `_news`) | V0b: test che con oggetto e corpo finti `festa` sia uno dei tre valori |
| id delle feste in `localStorage` | `lib/celebrate.ts`, `Common/CelebrationFeed.tsx`, `Board.tsx`, `ApplicationDetail.tsx` | V0b e V3: solo `notizia:<uuid>`, `stato:<uuid>:<stato>`, `ricerca:<giorno>`; mai titolo o azienda |
| riga «Altre N risposte positive» e testi vivi | `CelebrationFeed.tsx`, `LiveText.tsx` | V0b: la riga ha solo il numero; nessun testo salvato nel browser |
| testi vivi dell'indagine su azienda e selezionatore (nomi di persone) | `Jobs/Inquiry/*` → `LiveText` | V1: solo a schermo; niente `localStorage`, niente log |
| avviso del timeout del segno nel log del frontend | `lib/activity.ts` | V0b: solo stato e `source` (nome fisso del codice) |
| schermate e JSON del job delle misure (repo pubblico) | `.github/workflows/vivo-misure.yml`, `scripts/e2e.sh` | V0b: solo dati finti degli E2E, nessun `.env` vero, conservati 30 giorni |

Per i file nuovi non c'è ancora una riga da citare: la scrive la PR della tappa.

## Tappe
Ore della spec §9, con margine (30 % su V4c, V6a, V6b; 20 % le altre). Si aggiungono 30 min per ogni giro del critico
sulle tappe con interfaccia: **non sono nei totali** (fase 1 circa +2 h, fase 2 circa +3,5 h con un giro). Percorsi del frontend sotto `frontend/src/`.

| Fase | # | Cosa | Ore (con margine) | Dipende da | Modello |
|---|---|---|---|---|---|
| 1 | V0a | movimento, base | 11 (13,2) | — | opus |
| 1 | V0b | feste, attività, misure | 11 (13,2) | V0a | opus |
| 1 | V1 | ricerca viva | 6 (7,2) | V0b | sonnet |
| 1 | V4a | dato dei flussi | 7 (8,4) | V0b (client) | opus |
| 1 | V4b | flussi, bande | 5 (6) | V4a | sonnet |
| 1 | V3 | segno, festa, primo avvio | 9 (10,8) | V0b | sonnet |
| 2 | V2 | elenco, voto, scheletri | 10 (12) | fase 1 | sonnet |
| 2 | V4c | flussi, puntini | 10 (13) | V4b | sonnet |
| 2 | V5a | andamento, viste | 5 (6) | fase 1 | sonnet |
| 2 | V5b | andamento, trasformazione | 7 (8,4) | V5a | sonnet |
| 2 | V6a | profondità, aura, vetro | 11 (14,3) | V3, V2, V5a (`JobDetail`, `Totals`) | sonnet |
| 2 | V6b | tempo, impostazioni, collaudo | 9 (11,7) | V6a | sonnet |
| 2 | V7 | mappa e suoni | 7 (8,4) | V6b | sonnet |

Fase 1: 49 h, **circa 59 h** con il margine. Fase 2: 59 h, **circa 74 h**. Totale circa 133 h.
Opus solo dove si fissano contratti (V0a interfacce del movimento, V0b `Notizia.festa` e `celebrate`/`activity`,
V4a `Funnel.fermate`); dopo un fallimento su sonnet la tappa si rifà con opus.

## Parallelismo
| Onda | In parallelo (file disgiunti) | Si unisce |
|---|---|---|
| 1 | V0a da sola | V0a |
| 2 | V0b da sola | V0b |
| 3 | V1, V3, V4a | quando sono verdi, in qualsiasi ordine |
| 4 | V4b (può partire mentre V1 e V3 sono aperte) | V4b → **parere del capo** |
| 5 | V2, V4c, V5a | in qualsiasi ordine |
| 6 | V5b, V6a (dopo l'unione di V2 e V5a) | in qualsiasi ordine |
| 7 | V6b, poi V7 | in serie |

PR aperte l'08/12 che toccano gli stessi file: #294 (`Common/StatusBar.tsx` di V6a, `Jobs/Inquiry/useInquiry.ts` di V1,
`Jobs/InquiryDialog.tsx`): V1 parte dopo la sua unione o chiusura. #268: solo test.

---

## Fase 1

### V0a Movimento, base — spec §3.1, §3.2, §3.3, §3.5, §10
**Nuovi:** `lib/motion.ts`, `lib/motionCatalog.ts`, `lib/animate.ts`, `lib/canvasLayer.ts`, `Common/Busy.tsx`,
`styles/vivo-v1.css` … `vivo-v7.css` (vuoti), `frontend/tests/utils/motion.ts`,
`frontend/tests/unit/movimento-dom.ts`, `movimento-{modo,css,animate,canvas}.test.ts`,
`frontend/tests/vivo-ridotte-v0.spec.ts` (Impostazioni), `frontend/tests/vivo-piene.spec.ts`,
`third_party/linear-easing-generator/SOURCE.md`, `third_party/ui-element-samples/SOURCE.md`.
**Anche:** `docs/riuso/2026-12-08-searchjob-vivo.md`.
**Modificati:** i 10 file con `animate-spin` (`AgentErrors/AgentErrorCard`, `Applications/SendPreviewDialog`,
`Common/Phases`, `Jobs/AddJobDialog`, `Monitor/EventRow`, `Profile/ProfileLetter`, `Sources/Learn/LearnDialog`,
`ui/button`, `ui/progress`, `ui/sonner`), `Common/GlobalProgress`, `Common/CountUp` (riga 20),
`Profile/DocumentReading` (righe 17–29), `Collaudo/tema.css` (via il blocco a riga 984), `index.css` (riga 318),
`styles/tokens.css`, `Settings/GeneralSection.tsx`, `Settings/fields/generale.ts`, `Palette/CommandPalette.tsx`,
`routes/_layout.tsx` (una riga), `lib/pageTransition.ts`, `Jobs/JobsMap.tsx` (solo opzioni Leaflet, mappa creata a
riga 148), `frontend/tests/auth.setup.ts`.

**Interfacce prodotte:**
```ts
type MotionMode = "piene" | "ridotte" | "spente"
const MOTION_DEFAULT: MotionMode
readMotion(userId?: string): MotionMode;  applyMotion(mode): void
saveMotion(userId, mode): void             // rende esplicita la scelta
hasMotionChoice(userId?: string): boolean  // chiave presente e valida
useMotion(): MotionMode
useMotionFlags(): ReturnType<typeof motionFlags>  // modo + matchMedia + scelta: l'unico lettore di prefers-reduced-motion
motionFlags(mode, systemReduce: boolean, explicit: boolean): { particles; aura; tilt; firstRun; waves: boolean }
animate(el, keyframes, options?, reduced?: Keyframe[] | "fade" | null): Animation | null
flip(elements, mutate, options, main?): void;  const spring: string
withMotion(page, mode): Promise<void>   // tests/utils/motion.ts
```
**Test rosso di partenza** (`movimento-modo.test.ts`): chiave assente, vuota, `"boh"` e `localStorage` che lancia →
`readMotion("u1") === "piene"` e `hasMotionChoice` falso (vero dopo `saveMotion`); `motionFlags` sulle 12 combinazioni (tabella di §3.1: «piene», `reduce`, senza scelta
→ tutti e cinque `false`; con scelta → tutti `true`; «ridotte» e «spente» → tutti `false`; «piene», senza `reduce`, senza scelta → tutti `true`).
**Poi:** `movimento-css` (i 10 `@keyframes` classificati; ogni «move» ha la regola `ridotte`;
`prefers-reduced-motion` solo in `lib/motion.ts`), `movimento-animate` (per modo, spia su `el.animate`; `flip`;
stringa di `spring`; `useCountUp` mai negativo), `movimento-canvas` (DPR ≤ 2, contesto nullo, fermo a scheda nascosta
o fuori vista, pulizia).
**E2E:** spinner e `GlobalProgress` nei tre modi («In corso…» in «spente»); mappa e dialogo nei tre modi, in un test
parametrizzato; chiave assente → `data-motion="piene"`; chiave `ridotte`/`spente` rispettata.
**Fatto quando:** interruttore «Animazioni» e comando in palette cambiano `data-motion` subito; la suite E2E esistente
è verde in «spente»; CI verde.

### V0b Feste, attività, misure — spec §3.4, §3.6, §3.7, §3.8
**Nuovi:** `lib/celebrate.ts`, `lib/activity.ts`, `lib/motionGuard.ts`, `Common/CelebrationLayer.tsx`,
`Common/CelebrationFeed.tsx`, `Common/LiveText.tsx`, `Common/VivoLayers.tsx`, `Common/MotionNotice.tsx`,
`Notices/noticesQuery.ts`, `backend/searchjob/alembic/versions/0136_notifica_festa.py` (numero da ricontrollare),
`.github/workflows/vivo-misure.yml` (oggi c'è solo `check.yml`; lancia `scripts/e2e.sh --grep @misure` con
`VIVO_MISURE=1`, senza nominare i file), `frontend/tests/vivo-misure-v0.spec.ts`,
`frontend/tests/utils/misure.ts`, `backend/tests/notifications/test_festa_migration.py`, `third_party/canvas-confetti/SOURCE.md`.
**Modificati:** `Notices/NoticesButton.tsx` (solo `noticesQuery`), `routes/_layout.tsx` (monta `VivoLayers`),
`Common/Logo.tsx` (solo `data-st`), `frontend/playwright.config.ts` (`grepInvert: /@misure/`, tolto con `VIVO_MISURE=1`),
`docs/riuso/2026-12-08-searchjob-vivo.md`,
`backend/searchjob/notifications/{models,service}.py` (`notify` a riga 55), `mail/replies.py` (`_apply`, riga 220),
`dashboard/avvisi.py` (`Notizia` riga 38, `_news` riga 98), `backend/tests/{notifications,mail,dashboard}/`,
`frontend/src/client/*`.

**Interfacce prodotte (V1 e V3 le usano senza modificarle):**
```ts
celebrate(ev: { id: string; kind: "ok" | "acc"; origin?: DOMRect | { x: number; y: number } }): void
firstOfDay(key: "ricerca"): boolean
setActivity(state: "idle"|"think"|"search"|"party", source: string): () => void   // release
useActivity(): "idle"|"think"|"search"|"party"
<LiveText text={string} announce?={string} />   // announce va nella regione role="status"
noticesQuery(profileId)
```
Backend: `Notification.festa: str | None` (`"colloquio"` | `"positiva"`);
`notify(..., *, to_system=True, festa: str | None = None)`; `Notizia.festa: str | None`.
**Test rosso di partenza** (`backend/tests/mail/test_replies.py`): risposta `colloquio` → `festa == "colloquio"`;
`documenti` → `"positiva"`; `rifiuto`, `altro`, promemoria → `None`.
**Poi:** upgrade e downgrade della migrazione (righe esistenti con `festa` nulla); evento spento → nessuna notifica;
doppione nelle 24 ore → la prima. Unità `movimento-feste` (§3.6 e §3.8: dedup, lucchetto, coda, 10 s, 5 al giorno,
scheda nascosta, `saveData`, tre notizie nuove = una festa più riga riassuntiva; nessuna particella fuori da «piene» o
con `particles` falso), `movimento-attivita` (priorità `party > search > think > idle`, timeout 90 s / 5 min / 1,6 s),
`movimento-guard` (§3.4: mai alla prima sessione, nessun cambio senza «Sì», «No» tace 30 giorni), `firstOfDay`
(stesso giorno, giorno dopo, archivio che lancia), `LiveText` (§4 E9).
**E2E:** `reduce` senza scelta → avviso una volta, `data-motion="piene"`, nessun canvas dopo una notizia finta.
**Fatto quando:** `scripts/client.sh --verifica` verde; il job delle misure gira, è **sempre verde** (solo avviso) e
salva come artefatto le schermate a 390 e 1280 px nei tre modi chieste dagli spec `vivo-misure-v<n>`;
la PR riporta JS iniziale di partenza e p95; il budget JS è fissato nella PR (§3.4).

### V1 Ricerca viva — spec E1, E9
**Modificati:** `Jobs/SearchStatus.tsx`, `Jobs/SearchDetails.tsx`, `Jobs/useSearchRun.ts`, `Jobs/SearchButton.tsx`,
`Jobs/Inquiry/*`, `Common/Phases.tsx`, `styles/vivo-v1.css`. **Nuovi:** `tests/utils/vivo-v1.ts`,
`tests/unit/movimento-ricerca.test.tsx`, `tests/vivo-misure-v1.spec.ts`, `tests/vivo-ridotte-v1.spec.ts` (Annunci).
**Interfacce:** consuma `celebrate`, `firstOfDay`, `setActivity`, `LiveText`. Produce in `useSearchRun`
`onFinished(summary: { collected: number; pertinent: number; best: number | null })`.
**Test rosso:** `onFinished` + regola del premio: festa e avviso solo se senza errori, non annullata e
`pertinent >= 1`; mai due volte nello stesso giorno; `release()` del segno anche in errore e annullamento.
**E2E:** «spente»: contatori finali, avviso una sola volta nel giorno; «piene»: barra di fonte con animazione
`transform`; testo finale dell'indagine finta; «ridotte» (pagina Annunci): solo `opacity`.
**Fatto quando:** E2E di `search.spec.ts` e `indagine.spec.ts` verdi; test di motivo: avanzamento e premio.

### V4a Dato dei flussi — spec E6 (contratto e tabella di decisione), §11 A
**Modificati:** `backend/searchjob/insights/metrics.py` (`outcome` riga 66, `Outcome` riga 36),
`dashboard/service.py` (`Funnel` riga 66, `dashboard` riga 279, chiamata a riga 293), `backend/tests/dashboard/`,
`backend/tests/insights/test_metrics.py`, `frontend/src/client/*`.
**Interfacce prodotte:**
```python
class Stop(BaseModel): fase: Literal["inviata","risposta","colloquio"]; esito: Literal["rifiutata","ritirata","scaduta","senza_risposta","in_attesa"]; n: int
def _outcome(app, events, now) -> Outcome        # pura; conserva anche `within`
def outcomes_with_stops(session, apps, now, jobs_data: Mapping[uuid.UUID, dict]) -> list[tuple[Outcome, Stop | None]]
Funnel.fermate: list[Stop] = []
```
**Test rosso:** `inviate == offerte + Σn` con 5 candidature miste e **una sola** SELECT su `application_event`
(contatore come in `backend/tests/core/test_velocita_t4.py`).
**Poi:** una per ciascuna delle 8 righe della tabella e tutti i casi limite elencati in E6; profilo vuoto → `[]`.
**Fatto quando:** i test esistenti di `insights/` passano senza modifiche (stesso comportamento di `outcome()`),
client allineato, nessuna migrazione. Non in parallelo con un'altra tappa che rigenera il client.

### V4b Flussi, bande — spec E6
**Nuovi:** `Dashboard/FlowChart.tsx` (caricato con `import()`), `tests/utils/vivo-v4.ts`,
`tests/unit/movimento-flussi.test.tsx`, `tests/vivo-misure-v4.spec.ts`, `tests/vivo-ridotte-v4.spec.ts` (Dashboard).
**Modificati:** `Dashboard/Funnel.tsx`, `styles/vivo-v4.css`.
**Interfacce:** `FlowChart({ funnel: Funnel, highlight?: "colloqui" })`; funzione pura
`flowBands(funnel)` con le quattro larghezze di E6.
**Quando parte l'ondata:** `risposte` o `colloqui` crescono tra due letture della dashboard nella stessa sessione
(mai alla prima lettura).
**Test rosso:** `flowBands` monotone; zero e vuoto; `Σn + offerte ≠ inviate` → bande a zero e solo tabella;
`fermate` assenti.
**E2E:** etichette, numeri, esiti e tabella nascosta («spente»); con `page.route` sulla rotta della dashboard che alla seconda lettura dà
`colloqui + 1`, bande con animazione di 700 ms («piene»); «in attesa» tratteggiata, non grigia.
**Fatto quando:** `dashboard.spec.ts` verde, schermate nella PR; test di motivo: avanzamento.

### V3 Segno, festa, primo avvio — spec E4, E5, E13, §3.8(b)
**Nuovi:** `Common/FirstRun.tsx`, `lib/firstRun.ts`, `tests/utils/vivo-v3.ts`,
`tests/unit/movimento-segno.test.tsx`, `tests/vivo-misure-v3.spec.ts`, `tests/vivo-ridotte-v3.spec.ts` (Candidature). **Modificati:** `Common/Logo.tsx`, `Common/VivoLayers.tsx`,
`Sidebar/AppSidebar.tsx`, `Common/GlobalProgress.tsx`, `Applications/Board.tsx` (`data-app-id`, mutazione `move`),
`Applications/ApplicationDetail.tsx` (mutazione `status`), `styles/vivo-v3.css`.
**Interfacce:** consuma `celebrate`, `useActivity`, `setActivity`, `flip`, `spring`, `motionFlags`. Produce
`shouldPlay(userId): boolean`, `markDone(userId): void`.
**Test rosso:** regola «in avanti» (`inviata < risposta < colloquio < offerta`; `colloquio → offerta` sì,
`offerta → colloquio` no, da `rifiutata` sì, in errore mai; solo in `onSuccess`).
**E2E:** con `page.route("**/profiles/*/avvisi")` e `festa: "colloquio"`: un canvas in «piene», nessuno in «spente»;
spostamento a mano: «spente» → scheda in
«Colloquio» e testo della data; «piene» → la scheda ha un'animazione `transform` di 500–600 ms e il canvas è montato; `data-st` durante una ricerca finta; segno `idle` con animazione di 4,8 s;
primo avvio: tacche scaglionate, `Esc` ferma, seconda apertura non parte.
**Fatto quando:** `board.spec.ts` e `guscio.spec.ts` verdi; il primo contenuto non è ritardato da `FirstRun`;
test di motivo: premio e avanzamento. **Chiude la fase 1** insieme a V4b: collaudo breve del capo e suo parere.

## Fase 2 (dopo il parere del capo; le righe di codice si ricontrollano allora)

### V2 Elenco, voto, scheletri — spec E2, E3, E14 (e le righe in arrivo di E1)
File: `Jobs/JobsView.tsx` (`LoadingRows`), `Jobs/JobRow.tsx` (`isNew`), `Vote/Quadrant.tsx` (`animate`, `glow`), `Jobs/JobDetail.tsx`,
`Common/SkeletonShapes.tsx` (nuovo), `ui/skeleton.tsx` (`data-busy`), `Applications/ApplicationsPage.tsx`,
`Dashboard/DashboardView.tsx`, `styles/vivo-v2.css`, `tests/utils/vivo-v2.ts`, `tests/vivo-misure-v2.spec.ts`, `tests/vivo-ridotte-v2.spec.ts`.
Rosso: `glow` vero solo per 9 e 10 (8 e voto vuoto no). Poi raggruppamento ogni ~400 ms e blocco con puntatore o
fuoco sull'elenco, pulsante «N nuovi annunci»; altezze degli scheletri uguali alle schede;
tre righe nuove con voto 9, 10, 9 nello stesso gruppo → un solo alone, sulla riga del 10 (§3.6).
Fatto: E2E «piene» (FLIP 260 ms, lancetta 520 ms, `::after` 1,6 s), «ridotte» solo `opacity`.

### V4c Flussi, puntini — spec E6, §3.5
File: `Dashboard/FlowChart.tsx`, `Dashboard/FlowDots.ts` (nuovo), `tests/vivo-misure-v4.spec.ts`. Usa `lib/canvasLayer.ts`.
Rosso: puntini in proporzione ai numeri, zero puntini con banda zero, niente canvas fuori da «piene».
Fatto: canvas montato solo in vista, misura p95 nel job, modulo ≤ 20 KB.

### V5a Andamento, viste — spec E7 (senza animazione), E8
File: `Dashboard/Trend.tsx`, `Dashboard/Totals.tsx`, `Common/CountUp.tsx` (`startOnView`), `styles/vivo-v5.css`,
`tests/utils/vivo-v5.ts`, `tests/vivo-ridotte-v5.spec.ts`, `tests/vivo-misure-v5.spec.ts`. Produce `Trend({ days, view?, onViewChange? })`.
Rosso: `startOnView` non conta finché non è in vista. Fatto: tre viste con cambio secco; `.num-depth` solo se la
schermata a confronto lo giustifica; contrasto ≥ 4,5:1.

### V5b Andamento, trasformazione — spec E7
File: `Dashboard/Trend.tsx`, `Dashboard/trendGeometry.ts` (nuovo, `trendGeometry(days, view, w, h)` →
`[x, y, larghezza, altezza]` per giorno). Rosso: somme delle pile = totali, nessun negativo, giorni mancanti = 0.
Fatto: segni con `transform` di 640 ms e cascata ≤ 300 ms; modulo con `import()`.

### V6a Profondità, aura, vetro — spec E10, E11, §3.4
File: `Box/Box.tsx` (`tilt`, `light`), `lib/useTilt.ts`, `Common/Aura.tsx`, `Common/VivoLayers.tsx`, `ui/dialog.tsx`,
`Common/AppToaster.tsx`, `Common/StatusBar.tsx`, `Sidebar/AppSidebar.tsx`, `Palette/CommandPalette.tsx`
(«Ferma lo sfondo», chiave `searchjob:sfondo:<utente>`), `routes/_layout.tsx` (intestazione, riga 125),
`styles/vivo-v6.css`, `tests/utils/vivo-v6.ts`, `tests/vivo-ridotte-v6.spec.ts`, `tests/vivo-misure-v6.spec.ts` (anche il blur dei dialoghi), e per
`tilt`: `Dashboard/Totals.tsx`, `Dashboard/Agenda.tsx`, `Jobs/JobDetail.tsx` (voto). Il riquadro «Prima ricerca» si
individua con grep a inizio tappa e si nomina nella PR.
Rosso: chiave `searchjob:sfondo:<utente>` vuota, non valida o archivio che lancia → in movimento; `useTilt` massimo 6°, reset all'uscita, nulla con `pointer: coarse`.
Fatto: aura 28 s in pausa nei casi di §3.4; barre e avvisi senza `backdrop-filter`; contrasto sotto la barra ≤ 1,3:1
con schermata nella PR; testo senza `transform` 3D.

### V6b Tempo, impostazioni, collaudo — spec E12, §3.4
File: `Dashboard/Agenda.tsx`, `Obligations/*`, `Jobs/saveUndo.ts`, `Common/AppToaster.tsx`,
`Settings/GeneralSection.tsx`, `Settings/fields/generale.ts`, `.github/workflows/vivo-misure.yml`,
`docs/collaudo/voci.json`, `docs/collaudo/gruppi.json`, `styles/vivo-v6.css`, `tests/utils/misure.ts` (soglia), `tests/vivo-ridotte-v6.spec.ts`.
Rosso: conto alla rovescia in pausa con mouse e fuoco; chiave `searchjob:annulla:<utente>` (`5|10|30|sempre`,
di partenza 10, valori non validi → 10).
Fatto: sei voci nel gruppo «Movimento»; il job diventa bloccante solo se le ultime 10 esecuzioni valide su `main` sono
≤ 25 ms (conteggio nella PR), altrimenti resta avviso con il numero in roadmap.

### V7 Mappa e suoni — spec D1, D2, §7
File: `Jobs/JobsMap.tsx`, `lib/sound.ts` (nuovo, `playSound(name)`), `Settings/GeneralSection.tsx`,
`Settings/fields/generale.ts`, `styles/vivo-v7.css`, `tests/utils/vivo-v7.ts`, `tests/vivo-misure-v7.spec.ts`, `tests/vivo-ridotte-v7.spec.ts`,
`tests/unit/movimento-onde.test.ts`; agganci dei suoni: `lib/celebrate.ts` (feste), `Jobs/useSearchRun.ts` (fonte
letta), `Applications/Board.tsx` (scheda spostata).
Rosso: `AudioContext` sospeso, scheda nascosta, due suoni uguali entro 300 ms, interruttore spento, «spente» → nessun
suono; chiave `searchjob:suoni:<utente>` vuota, non valida o che lancia → spenti; posizione delle onde giusta dopo
uno zoom e nessuna onda con `waves` falso. Fatto: suoni spenti di base, volume ≤ 0,045; onde nel pannello Leaflet, senza intercettare i clic.

## Casi da non dimenticare (Review Focus)
1. `localStorage` che lancia: l'app parte, modo «piene», nessuna festa ripetuta in ciclo (V0a, V0b).
2. Scheda in background per ore con più risposte: al ritorno una festa sola (V0b).
3. Cambio di profilo con notizie vecchie non lette: nessuna festa per arretrati oltre 24 ore (V0b).
4. Profilo vuoto o senza candidature: flussi, andamento e totali non si rompono (V4a, V4b, V5a).
5. Clic durante un'animazione: il clic arriva (V3, V6a).

## Chiusura di ogni fase
`check.sh` in CI verde, prova reale, `docs/roadmap.md` e `docs/architettura.md` aggiornati, nota nella roadmap sul
colloquio del diagramma che può superare `Funnel.colloqui` (E6), `py -3 -I scripts/riunisci_errori.py`,
retrospettiva con confronto sonnet/opus, nessun branch o worktree rimasto.

## Registro di avanzamento
| Tappa | PR | Stato | Inizio | Fine | Note |
|---|---|---|---|---|---|
