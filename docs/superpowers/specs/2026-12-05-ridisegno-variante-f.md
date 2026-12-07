# R0 — Ridisegno variante F nell'app vera

- **Data:** 05/12/2026
- **Stato:** approvato dal capo il 06/12/2026 (decisioni in §5.0); piano:
  `docs/superpowers/plans/2026-12-06-ridisegno-variante-f.md`.
- **Fonte di verità della grafica:** artefatto «Prototipo SearchJob»
  https://claude.ai/artifact/VFBbFEvLRQHKoyS6Z7nXcm (versione `1796510537-181e`), ricostruito identico da
  `docs/design/prototipo/` (`README.md`).
- **Documenti sorgente (non si ripetono qui):** `prototipo/MODIFICHE-UTENTE.md` (scelte dell'utente per pagina, valgono
  più di quelle degli agenti), `prototipo/CRITICA-AGENTI.md` (voci `C<n>`, «Scelte dell'utente» `S1–S17`, registro),
  `prototipo/CRITICA-UTENTE.md`, `prototipo/BACKEND-NUOVO.md`, `prototipo/SPEC-DA-AGGIORNARE.md`,
  `docs/design/guida-stile.md`.

## 1. Obiettivo e limiti

Portare nell'app vera (`frontend/`, e il backend che serve) grafica, pagine, finestre e funzioni del prototipo
variante F, senza perdere nulla di ciò che l'app fa oggi.

| Limite | Regola |
|---|---|
| Schermo | Solo PC: si progetta e si prova a **1366×768**, con riduzione fino al 200 % (barra a icone sotto 1200 px effettivi, elenco e dettaglio impilati sotto 900). Nessun lavoro per telefono (decisione dell'utente del 03/12/2026): le regole `touch:` esistenti restano ma non si estendono. |
| Tema | Solo scuro (S16). Nessun token del tema chiaro, nessuna classe `dark:`. |
| Privacy | Invariata: `privacy.pseudonymize()` prima di ogni testo verso un provider cloud, documenti d'identità al cloud solo con conferma ogni volta, nessun dato reale nei test. Il ridisegno non apre nessun flusso nuovo verso l'esterno senza una riga in questo spec e l'ok del capo. |
| Dipendenze | Nessuna nuova. Inter 4.1 e Geist Mono 1.9.2 (SIL OFL 1.1) sono già nel repo in `docs/design/prototipo/fonts/`: si **copiano** in `frontend/src/assets/fonts/` con i due file di licenza. Si tolgono `@fontsource-variable/ibm-plex-sans` e `@fontsource/ibm-plex-mono` da `package.json` (una dipendenza in meno). |
| Metodo | TDD per ogni tappa: prima il test (unitario, contratto API o E2E), poi il codice. |
| Profilo vuoto | Ogni pagina e finestra si prova anche con profilo, preferenze e documenti vuoti: nessun errore, stato vuoto con il passo successivo. |
| Estendibilità | I token sono l'unico posto dei valori grafici; i componenti di base (R3) hanno un'interfaccia piccola; ogni funzione nuova del backend ha uno schema tipizzato e un test di contratto. |

## 2. Sistema grafico

### 2.1 Dove stanno i token

- **File unico:** `frontend/src/styles/tokens.css`, importato in cima a `frontend/src/index.css`. Contiene solo
  variabili CSS su `:root`. I nomi sono quelli del prototipo (`--bg`, `--s1…--s4`, `--tx…`), così
  `components/Collaudo/tema.css` li riusa senza tradurli (§2.6).
- **Nomi di shadcn come alias:** in `index.css` `--background`, `--card`, `--primary`, `--border`, `--ring`… diventano
  `var(--…)` dei token nuovi, così i componenti `components/ui/*` funzionano senza riscritture.
- **Valori in OKLCH.** Il prototipo usa esadecimali; in `tokens.css` si scrivono in `oklch()` (conversione qui sotto,
  arrotondata; l'esadecimale resta nel commento come riferimento). `scripts/design/contrasti.mjs` oggi legge gli
  esadecimali come fonte dei contrasti: in R1 impara a leggere `oklch()` (conversione OKLCH → sRGB scritta da noi,
  ~30 righe, nessuna libreria) e misura le coppie testo/superficie della tabella.

### 2.2 Colori

| Token | OKLCH | Hex (prototipo) | Uso |
|---|---|---|---|
| `--bg` | `oklch(19.6% 0.006 271)` | `#141518` | fondo, barra laterale, barra di stato |
| `--s1` … `--s4` | `oklch(21.8% 0.006 271)` · `24.4% 0.006 271` · `27.2% 0.006 258` · `29.2% 0.006 258` | `#191A1D` `#1F2023` `#25272A` `#2A2C2F` | superfici: area di lavoro, riquadri, righe al passaggio, selezionato |
| `--line` / `--line2` | `oklch(29.2% 0.006 258)` / `oklch(33.6% 0.006 258)` | `#2A2C2F` / `#35373A` | divisori, bordi dei chip |
| `--edge` | `oklch(31.6% 0.006 258)` | `#303235` | bordo dei riquadri (~1,6:1) |
| `--field` | `oklch(55.9% 0.005 271)` | `#737477` | bordo dei campi (≥ 3:1) |
| `--tx` / `--tx2` / `--tx3` / `--txd` | `oklch(95.5% 0.004 271)` · `84.1% 0.004 248` · `78.6% 0.003 265` · `64.0% 0.005 271` | `#EFF0F3` `#C9CBCD` `#B8B9BB` `#8B8C8F` | testo primario, secondario, terzo, spento (solo segnaposto e testo che non informa) |
| `--acc` (+ `-h`, `-s`) | `oklch(72.0% 0.164 45)` · `76.9% 0.149 48` · `27.0% 0.035 45` | `#F67E42` `#FF9459` `#352118` | arancio «lancetta» (§2.3) |
| `--ok` `--wa` `--er` `--info` | `oklch(77.9% 0.100 160)` · `84.1% 0.110 91` · `71.9% 0.131 22` · `78.0% 0.070 240` | `#7BCBA1` `#E6C873` `#EB817F` `#8FBEE0` | stati, sempre con icona o testo; versioni `-s` per i fondi tenui |
| `--zb` / `--zl` / `--zh` / `--zx` neutri | `oklch(62.0% 0.006 265)` … | `#84868A` `#6D6F72` `#BCBEC2` `#9C9EA2` | bordo, filo e luce dei riquadri senza tinta |

**Tinte per significato** (S10), a pari luminosità OKLCH (bordo `--zb` 62 %, luce `--zh` 80 %, croma 0,060–0,065):

| Classe | Tinta | Tonalità | Significato |
|---|---|---|---|
| `.f-ice` | ghiaccio | 231 | tempo e scadenze |
| `.f-sage` | salvia | 155 | valutazione (voto, soglia, criteri, confronto di annunci e offerte) |
| `.f-sand` | sabbia | 78 | ricerche e fonti |

Regole (da `prototipo/preciso.css`, «REGOLE GRAFICHE»): tinte solo sui riquadri di pagina, mai sulle finestre né
dentro; senza significato, grafite neutra. Il catalogo titolo → tinta (`ZT` del prototipo, controllato da
`tinte.py`) diventa `frontend/src/styles/tints.ts` e un test unitario che lo verifica sui componenti `Box`.

### 2.3 Arancio con un solo uso

`--acc` segna **un riferimento su una scala**: la lancetta del quadrante del voto, la soglia su una scala, l'ora nella
giornata, il tetto della spesa. Mai interruttori, grafici, avanzamento, spinner, focus, selezione, stati o link.
Selezione = fondo `--s4` + barra a sinistra `--tx`; focus = anello 2 px `--tx`; interruttore acceso = `--tx`;
barre dei dati `--tx2`; pulsante primario bianco (`--tx` su `--bg`). Eccezione dichiarata: il logo.

### 2.4 Tipografia, spazi, bordi, movimento

| Gruppo | Valori |
|---|---|
| Caratteri | Inter (testo e numeri, `tabular-nums`), Geist Mono solo per tasti, chiavi, codici e nomi di file (mai date). `@font-face` locali, `font-display: block`, ripiego Segoe UI con `size-adjust`. |
| Scala (7 misure) | `--t-12` etichette brevi · `--t-13` spiegazioni · `--t-14` corpo · `--t-15` titoli di riquadro (16 dove il prototipo lo usa) · `--t-20` · `--t-26` titolo di pagina · `--t-44` numero grande. Pesi 400/500/600. |
| Spazi | `--sp-1…--sp-6` = 4/8/12/16/24/32; testata di pagina → contenuto 24; larghezze: piena o lettura 760 px. |
| Raggi | 4 (chip), 6 (pulsanti, campi), 10 (riquadri), 14 (finestre), pillola per badge. |
| Bordi | riquadro `--edge` ~1,6:1 senza anello nero; contorno forte (`--zb`, ≥ 3:1) solo al passaggio, focus e selezione; ombra solo su finestre e menu. |
| Movimento | una curva `--ease: cubic-bezier(.2,0,0,1)`; durate `--d-fast` 160, `--d-mid` 200, `--d-slow` 240 ms; 70 ms tra un elemento e il successivo; cambio pagina con dissolvenza 160 ms (S15). Con `prefers-reduced-motion` stato finale subito e «Rivedi» con tre fermi immagine. Sostituisce la curva `(.2,.8,.2,1)` e la tabella «Animazioni» della guida di oggi. |

### 2.5 Regola lint «niente colori scritti nei componenti»

Nuovo controllo `scripts/design/colori.mjs`, chiamato da `scripts/check.sh` (quindi in CI), con test in
`frontend/tests/unit/`:

- fallisce se in `frontend/src/**/*.{ts,tsx,css}` compare `#rgb`/`#rrggbb`, `rgb(`, `rgba(`, `hsl(`, `oklch(` o
  `color-mix(` fuori da `styles/tokens.css`, `index.css` (solo alias) e `vendor/`;
- fallisce sulle classi Tailwind con colori di tavolozza (`text-red-500`, `bg-[#…]`, `border-zinc-…`);
- fallisce se `--acc` è usato fuori dall'elenco chiuso dei componenti «scala» (`Vote/Quadrant`, `Scale`, `Logo`,
  `DayClock`, `BudgetBar`);
- eccezioni solo con commento `colori-ok: <motivo>` sulla stessa riga, contate e stampate.

La regola vale da R1 per i file nuovi e da R10 per tutto (le tappe R4–R9 tolgono i colori scritti dalle pagine che
toccano; `colori.mjs --conta` dice quanti ne restano, e il numero non cresce, come `mypy.sh`).

### 2.6 Collegamento con `components/Collaudo/tema.css`

La finestra di collaudo (spec `2026-12-05-finestra-collaudo-design.md`, branch `finestra-collaudo-f1`, PR #136
aperta) definisce in `tema.css` le stesse variabili del prototipo, limitate a `.collaudo { … }`, e prevede che
«quando i token arrivano nel repo, `tema.css` li richiama invece di ridefinirli». In R1:

1. se la finestra di collaudo è già su `main`, R1 toglie da `tema.css` le variabili che `tokens.css` definisce con lo
   stesso nome e lascia solo ciò che è proprio della finestra; un test controlla che nessun nome sia definito due volte;
2. se non lo è ancora, l'incarico della sessione finestra-collaudo riceve la regola: importare `styles/tokens.css` e
   non ridefinire i nomi.

In R10 il Collaudo riceve solo la grafica comune (componenti di R3), senza cambi di funzione.

## 3. Pagine e finestre

### 3.1 Elenco: rotta di oggi → nuova

Le rotte di oggi sono in `frontend/src/routes/`. «Uguale» = stessa rotta, cambia solo il disegno.

| Pagina o finestra del prototipo | Oggi | Nuova | Cosa cambia | Tappa |
|---|---|---|---|---|
| Guscio: barra laterale a gruppi (Lavoro / Io / Sistema), testata con data e ora, barra di stato, «Avvisi» unico | `_layout.tsx`, `Sidebar/*`, `Common/StatusBar.tsx`, `Notifications/Bell.tsx`, `Tasks/ActivityButton.tsx`, `AgentErrors/ErrorsButton.tsx` | uguale | Un solo centro «Avvisi» (Da fare tu + Notizie) al posto di Attività, Da sistemare e campanella (C28); attività in corso solo nella barra di stato, che si apre; «Salvato alle …» apre «Le mie azioni» con Annulla (C127); «Vai al contenuto», focus sul titolo e annuncio al cambio pagina (C93–C99) | R2 |
| Ctrl K | `Palette/*` | uguale | Sezioni di Impostazioni e Profilo con sinonimi, pagine recenti, date in parole (C26, #39) | R2 (interfaccia), backend F48 |
| Primo avvio | `Onboarding/*` | uguale | 4 passi senza password: CV letto sul PC senza AI, scelta dell'AI (consigliata secondo la memoria del PC), dati letti, cosa cerchi; «Continua senza AI» (C8, C33) | R7 |
| Pannello | `/` (`index.tsx`, `Dashboard/*`) | uguale | Numeri in cima, niente titolo con la data né «Dall'ultima volta»; «Nuovi annunci migliori» con quadrante e voto, «N con voto 7 o più» | R4 |
| Annunci (elenco, dettaglio, mappa) | `/annunci`, `Jobs/*` | uguale | Colonna «Voto» con quadrante; separatore «Sotto il voto 7»; dettaglio con quadrante grande, «9/10 · Ottimo · 86 punti», «Perché 9/10», «Rivaluta» animato; «Candidati» crea la bozza e resta (toast Apri/Annulla); «Salva» interruttore con Annulla; stato sulla riga del titolo; ordine «Migliori vicino a casa» (C24); mappa con il voto nei cerchi | R4 |
| Confronto annunci | `/annunci/confronta` | uguale | Solo grafica (tinta salvia) | R4 |
| Nuova ricerca (finestra) e «Le mie ricerche» | `Jobs/JobsSearchBar.tsx`, `SavedSearchTabs.tsx` | finestra in `/annunci` | Costruttore a gruppi, stima «≈ N annunci», mansioni del profilo come chip già scelti, distanza predefinita visibile, ricerche salvate con nome, frequenza, avviso, Duplica, nuovi e ultima esecuzione; «Ferma la ricerca» e «Rimanda di un'ora» | R5 |
| Statistiche | `/risultati` (`Insights/*`) | `/statistiche` (con rinvio da `/risultati`) | Rinominata; aree colorate; «Voti degli annunci» da 10 a 1 con quadrante, in arancio i voti da avviso | R4 |
| CV | `/cv` (`CvStudio/*`) | uguale | Editor a tre colonne; sezioni nuove, QCER, azioni AI per campo con prima/dopo, modello a due colonne, 1–2 pagine, TXT, Duplica/Elimina versioni, ATS con un clic; dato da confermare = segnaposto solo nell'editor (C5, C35) | R6 |
| Profilo (dati, esperienze, competenze, documenti, risposte, **Suggerimenti**) | `/profilo` (`Profile/*`) | uguale | Senza sottotitolo, più arioso; «Modifica» sul posto con «inserito a mano» (C125); documenti con «Visualizza» (anteprima per pagina, «Apri l'originale»); elimina con Annulla; lettura animata dei documenti; sezione «Suggerimenti» (§3.5) | R7 |
| Preferenze | `/preferenze` (`Preferences/*`) | uguale | Salvataggio automatico con Annulla; soglia come 10 pulsanti con quadrante; «Dove vuoi lavorare» prima voce; gruppo remoto ed estero, livello, tirocinio, valuta | R7 |
| Aziende | `/aziende` (`Companies/*`) | uguale | Spontanee e agenzie (iscrizione, referente, richiamo), «Chi conosco qui», link alle recensioni | R8 |
| Contatti | `/contatti` (`Contacts/*`) | uguale | Solo grafica più richiamo delle agenzie | R8 |
| Candidature, colloquio, offerta | `/candidature`, `/offerte` (`Applications/*`, `Offers/*`) | `/candidature`; colloquio e offerta come sottopagine (`/candidature/colloquio/$id`, `/candidature/offerta/$id`); `/offerte` resta come elenco con rinvio | «Inviata (segnata da te)» (C23); titolo e lettera modificabili prima di «Compilo», poi sola lettura con «Modifica e ricompila» (C22); «Elimina bozza»; fasi dell'invio animate; tipo di colloquio; «Rispetto al mercato» | R8 |
| Inserimento a mano (finestra) | `Jobs/AddJobDialog.tsx`, `/importa` | finestra «Aggiungi» in Candidature e Annunci | Link, testo, foto letta, candidatura fatta fuori con canale e data (§3.6) | R8 |
| Obblighi e Registro CPI | `/obblighi` (`Obligations/*`) | uguale | Registro con le voci nuove (§3.7) | R8 |
| Collegamenti | `/collegamenti`, `/connettori` | `/collegamenti` (`/connettori` rinvia) | Solo grafica e guida in 3 passi per gli avvisi email (C34) | R9 |
| Impostazioni (colonna a sinistra, 10 sezioni) | `/settings/$section`: generale, sicurezza, ai, sistema, ricerca, candidature, connettori, notifiche, avanzate | `/settings/$section`: generale, fonti, valutazione, candidature, notifiche, ai, sicurezza, manutenzione, registro, avanzate | `ricerca` → `fonti` + `valutazione`; `sistema` → `manutenzione`; `connettori` → Collegamenti e «Avanzate › Connettori»; nuova `registro`; vecchi indirizzi rinviano. Generale: «Mostra dettagli tecnici» sempre acceso, tolte «Pagina che si apre per prima», «Dati dai documenti», «Voci che stanno altrove»; gruppo «Leggibilità e tastiera» (C3, C97) | R9 (Candidature: R8) |
| Impara un sito (finestra) | `Sources/*` | finestra da Impostazioni › Fonti | Eventi in tempo reale, pausa con domanda, «Apri la pagina di accesso», riconoscimento dell'accesso, «Rifai accesso», «Dimentica credenziali» | R9 |
| Intelligenza artificiale | `Settings/AiSection.tsx`, `KeysSection.tsx`, `RolesSection.tsx` | `settings/ai`, `ai-ruoli`, `ai-modelli`, `ai-chiavi`, `ai-budget` | 21 ruoli, catalogo con esclusioni, chiavi con tetto per provider e salvataggio automatico, stima del mese | R9 |
| Monitor | `/monitor` | uguale | Solo grafica | R10 |
| Collaudo | `/collaudo` (PR #136) | uguale | Solo grafica (§2.6) | R10 |
| Admin (utenti, errori) | `/admin`, `/errori` | `/admin` con linguette Utenti ed Errori (`/errori` rinvia) | Modifica con salvataggio automatico e Annulla | R10 |
| La settimana | — (era solo nel prototipo) | tolta | L'utente non vuole il resoconto settimanale (§5, scelta J) | — |
| `/componenti` | pagina di sviluppo | uguale | Diventa la vetrina dei componenti di R3 | R3 |

### 3.2 Voto da 1 a 10 con quadrante

- Il punteggio 0–100 resta nel backend (`JobMatch.score`); il **voto** è derivato: `voto = clamp(1, 10, floor(score/10
  + 0.5))` (arrotondamento «metà in su», uguale in Python e TypeScript; `round()` di Python arrotonda al pari e non va
  usato). La funzione sta in un posto solo nel backend e l'API restituisce `vote` accanto a `score` (F1).
- Etichette: Da evitare, Pessimo, Scarso, Debole, Sufficiente, Discreto, Buono, Molto buono, Ottimo, Eccellente.
- Quadrante (componente `Vote/Quadrant` di R3): 10 tacche e la lancetta in `--acc`; tacche 1–4 `--txd`, 5–6 `--tx2`,
  7–10 `--tx`; il 10 ha il doppio anello. Misure: riga (20 px), dettaglio (64 px), pulsante della soglia.
- Ovunque: Annunci (elenco, dettaglio, mappa), Pannello, Preferenze, Impostazioni › Valutazione, Statistiche, Registro
  («Soglia: voto 7 → voto 6»). Il rapporto soglia–voto è una scelta (§5, C).

### 3.3 Criteri e pesi a 4 livelli (Impostazioni › Valutazione)

Per ogni criterio un selettore a 4 pulsanti **Non conta · Poco · Conta · Molto**, con i punti sotto ogni livello;
i punti li calcola SearchJob. Gruppi: «A favore», «Contro», «Tetto al punteggio» (requisito obbligatorio mancante:
nessun tetto, max 70, 50, 30) e «Annunci poco affidabili» (Fermi o vecchi; Fatti male). Elenco dei criteri:
`MODIFICHE-UTENTE.md` § Impostazioni › Valutazione. Ogni cambio va nel Registro con Annulla. I punti di ogni livello
sono una scelta del capo (§5, C). Backend: F3–F6.

### 3.4 Statistiche

Pagina `/statistiche` per aree con tinta (salvia per i voti, sabbia per ricerche e fonti, ghiaccio per tempi e
scadenze). Riquadri: imbuto delle candidature, andamento, mansioni, fonti, «Voti degli annunci» (conteggio per voto
10 → 1, ognuno col quadrante, voti ≥ soglia segnati con la lancetta). Dati da `GET /profiles/{id}/insights`
(`insights/stats.py`, c'è già) più la distribuzione dei voti (F7). Esperimenti A/B solo in «Avanzate».

### 3.5 Profilo › Suggerimenti

Elenco di suggerimenti con **perché, peso, azione e «Non mi interessa»**: documenti e attestati chiesti dagli annunci,
competenze mancanti ricorrenti, corsi per le lacune (ricerca solo al clic), date mancanti e buchi del CV. Riusa
`cv/quality.py` (`Suggestion`), `jobs/learning.py` (`recurring_gaps`), `api/routes/courses.py`; nuovo solo
l'endpoint che li riunisce e ordina per peso (dai criteri del punteggio) e il «Non mi interessa» per profilo (F34).
Sostituisce i riquadri sparsi `Profile/Gaps.tsx`, `FreeCourses.tsx`, `CvQuality.tsx` nella pagina Profilo.

### 3.6 Inserimento a mano

Finestra «Aggiungi» con quattro schede: **Link**, **Testo**, **Foto dell'annuncio** (stessa lettura animata dei
documenti, poi `import_manual` sul testo letto), **Candidatura fatta fuori** (canale: passaparola, agenzia, di
persona, telefono, email, sito; data). Tutto entra nel Registro. Il segnalibro «Aggiungi a SearchJob» c'è già
(T2: `/importa`, `lib/bookmarklet.ts`, `Settings/SaveFromSite.tsx`): si sposta in Impostazioni › Fonti con la
spiegazione. Backend: F25–F28.

### 3.7 Registro per il Centro per l'impiego

`/obblighi` › Registro (`Obligations/ActivityJournal.tsx`, `obligations/journal.py`): oggi legge candidature,
risposte, solleciti, annunci salvati (interruttore) e corsi. Si aggiungono: annunci aggiunti a mano, candidature fatte
fuori con canale, colloqui con tipo ed esito. Il PDF per il CPI resta senza annunci salvati di serie. Le voci delle
Impostazioni («Soglia …») non entrano nel Registro CPI: stanno nel Registro delle modifiche (Impostazioni › Registro).

## 4. Funzioni del backend, una per una

Verifica con `grep` su `backend/searchjob/` il 05/12/2026 (worktree di questo spec, `main` a `352c70e4`).
«Sì» = esiste e si collega; «In parte» = esiste la base, manca il pezzo scritto in «Cosa fa»; «No» = da costruire.

| # | Funzione | Cosa fa | Da dove viene | C'è già? | Collegamento | Ok del capo |
|---|---|---|---|---|---|---|
| F1 | Voto 1–10 | `vote` derivato da `score` nell'API, una funzione sola | prototipo (MODIFICHE-UTENTE) | No (c'è `JobMatch.score`, `jobs/score.py`) | R4 | ok del capo 06/12/2026 |
| F2 | Soglia come voto | soglia mostrata e scelta come voto; Registro scritto come voto | prototipo | In parte: `score_threshold` = 70 (`settings/models.py:11`) | R4, R7, R9; scelta C | ok del capo 06/12/2026 |
| F3 | Pesi a 4 livelli | criteri del punteggio configurabili per livello, salvati per profilo | prototipo | No: pesi fissi in `jobs/rules.py::soft_adjustment` (+5/−15 stipendio, +5/−20 distanza, −10 contratto, −5 turni) | R9; scelta C | ok del capo 06/12/2026 |
| F4 | Criteri nuovi «a favore» | appena uscito, benefit, competenze in più | prototipo | No | R9 | ok del capo 06/12/2026 |
| F5 | Criteri nuovi «contro» | orario diverso, esperienza più alta, modo di lavorare («Dove si lavora», C31), livello diverso (C84), agenzia | prototipo, SPEC-DA-AGGIORNARE | In parte: `Preferences.work_modes` (`profiles/preferences.py`), `cv/fidelity.experience_years`, `agencies_excluded` (`jobs/rules.py`) | R9 | ok del capo 06/12/2026 |
| F6 | Affidabilità a 4 livelli | stale, repost, gone, senza scadenza, più città, pagina disordinata, sotto i minimi; nuovi: testo vago, stipendio non indicato, email personale | prototipo | In parte: `stale_malus`, `repost_malus`, `ghost_*_malus`, `minimi_malus` (`settings/models.py`), `jobs/staleness.py` | R9 | ok del capo 06/12/2026 |
| F7 | Distribuzione dei voti | conteggio annunci per voto per Statistiche e Pannello | prototipo | In parte: `insights/stats.py`, `GET /profiles/{id}/insights` | R4 | ok del capo 06/12/2026 |
| F8 | Conteggi coerenti | «Tutti» e «Sopra la soglia» dal database con la soglia corrente | C88 | No | R4 | ok del capo 06/12/2026 |
| F9 | Ordine «Migliori vicino a casa» | punteggio − 1 per minuto oltre i 15, mostrato | C24 | No | R4 | ok del capo 06/12/2026 |
| F10 | Limite d'età nel «Perché» | riconosce «massimo N anni» nel testo | C121 | No | R4 | ok del capo 06/12/2026 |
| F11 | Truffa: conferma prima di candidarsi | chiede conferma se `scam_flags` non è vuoto | spec §7.4 | In parte: `jobs/scam.py`, `scam_flags` | R8 | ok del capo 06/12/2026 |
| F12 | Ricerche salvate complete | nome, frequenza, avviso dei nuovi, Duplica, conteggio dei nuovi, ultima esecuzione | prototipo | In parte: `jobs/saved_search.py`, `api/routes/saved_searches.py` (9 filtri, migrazione 0094) | T3 (otto funzioni), R5 | ok del capo 06/12/2026 |
| F13 | Stima «≈ N annunci» | conta sui dati già raccolti con i filtri della finestra | prototipo | No (filtri in `jobs/saved_filters.py`) | R5 | ok del capo 06/12/2026 |
| F14 | Filtri verso le fonti | età massima per Adzuna, raggio per Jooble | prototipo | In parte: `max_days_old` fisso a 30 (`jobs/sources/adzuna.py`) | R5 | ok del capo 06/12/2026 |
| F15 | Ferma e rimanda la ricerca | «ferma» tiene gli annunci già valutati, «rimanda di un'ora», con Annulla | C126 | No: `api/routes/tasks.py` ha solo `retry` | R5 | ok del capo 06/12/2026 |
| F16 | Eventi della ricerca | per fonte: risposta, numero, errore, nuovo tentativo | prototipo | No (riuso: SSE di `api/routes/monitor.py`) | R5 | ok del capo 06/12/2026 |
| F17 | «Le mie azioni» con Annulla | registro per profilo: azione, ora, inverso; letto da barra di stato e Ctrl K | C127, C23, C27, C73, C103 | No: `api/routes/actions.py` registra altro | R2 (interfaccia), backend in R4 | ok del capo 06/12/2026 |
| F18 | Annunci salvati con Annulla | interruttore «Salva» | C27 | Sì: `JobMatch.saved_at` (T5) | T5, R4 (solo Annulla via F17) | ok del capo 06/12/2026 |
| F19 | «Elimina bozza» | cancella una candidatura in bozza | C25 | No: nessuna rotta DELETE per le candidature | R8 | ok del capo 06/12/2026 |
| F20 | Modalità di invio | «Da solo / Dopo il mio ok / A mano» per tutte le candidature | S5, C43 | In parte: `apply_mode` manuale/approvazione/automatica (`profiles/models.py`); l'invio automatico a ogni ricerca **non è costruito** (spec §8.4) | R8; scelta A | ok del capo 06/12/2026 |
| F21 | Predefiniti 3 al giorno e minimo 75 | valori di serie dei limiti | S14 | In parte: `daily_apply_cap`, `min_apply_score` esistono ma valgono `None` (`settings/models.py:18-19`); i documenti del prototipo dicono «già così», non è vero | R8; scelta A | ok del capo 06/12/2026 |
| F22 | Email in uscita con Annulla | **invio diretto, decisione del capo del 07/12/2026** (nessuna finestra per annullare; in «Da solo» l'invio parte subito). Ritiro sui portali solo dove il sito lo permette | S5 | No | R8; scelta A | ok del capo 06/12/2026 |
| F23 | Avviso dopo ogni invio | notifica con link alla candidatura | S5 | In parte: notifiche (`notifications/`) | R8 | ok del capo 06/12/2026 |
| F24 | «Inviata (segnata da te)» | stato finché il controllo IMAP non trova la conferma | C23 | In parte: `applications/mail_check.py` | R8 | ok del capo 06/12/2026 |
| F25 | Titolo e lettera approvati | modificabili prima di «Compilo», modello per l'invio automatico | S17, C22 | No | R8 | ok del capo 06/12/2026 |
| F26 | Copia dell'annuncio | testo e PDF salvati alla candidatura, con la data | CRITICA-UTENTE #25 | No (c'è solo `applications/forms/snapshot.py` per le schermate dei moduli) | R8 | ok del capo 06/12/2026 |
| F27 | Candidatura fatta fuori | canali passaparola, agenzia, di persona, telefono, email, sito; data | C4, S3 | In parte: `Application.channel` (email/modulo) | R8 | ok del capo 06/12/2026 |
| F28 | Foto dell'annuncio | lettura della foto, poi `import_manual` | C4, S3 | In parte: `jobs/manual.py::import_manual`, lettura immagini dei documenti | R8 | ok del capo 06/12/2026 |
| F29 | Segnalibro «Aggiungi a SearchJob» | pagina `/importa` e bookmarklet | S3 | **Sì** (T2: `api/routes/jobs.py`, `frontend/src/lib/bookmarklet.ts`); `BACKEND-NUOVO.md` lo dava per nuovo | T2; R9 sposta solo la spiegazione | ok del capo 06/12/2026 |
| F30 | Registro CPI completo | annunci a mano, candidature fatte fuori, colloqui | C4 | In parte: `obligations/journal.py` | T5, R8 | ok del capo 06/12/2026 |
| F31 | Tipo di colloquio ed esito | RU, tecnico, in inglese, di gruppo; punti da chiarire dalle Preferenze; esito salvato | C85, #24 | In parte: `applications/interview.py`, `applications/ics.py`, `assistant/interview_sim.py` | R8 | ok del capo 06/12/2026 |
| F32 | Offerta: rispetto al mercato | stipendi degli annunci raccolti (mansione, raggio, 60 giorni) | C124 | In parte: `jobs/manual.parse_salary_it`, `rules.monthly_net` | R8 | ok del capo 06/12/2026 |
| F33 | Offerta dall'email | estrazione dei dati, lordo stimato, minimi CCNL solo da tabelle ufficiali | #26, #27 | In parte: `offers/service.py`, `offers/negotiate.py`, `jobs/ccnl.py` | R8 | ok del capo 06/12/2026 |
| F34 | Suggerimenti del Profilo | endpoint unico ordinato per peso, «Non mi interessa» per profilo | richiesta dell'utente | In parte: `cv/quality.py`, `jobs/learning.py::recurring_gaps`, `api/routes/courses.py` | R7 | ok del capo 06/12/2026 |
| F35 | Elimina documento con Annulla | cancellazione morbida con scadenza; conteggio dei dati che resterebbero senza fonte | prototipo | In parte: `documents/manage.py::delete_document(keep_data)`, `DELETE /documents/{id}` | R7 | ok del capo 06/12/2026 |
| F36 | Lettura animata | posizioni del testo (parole PDF, riquadri OCR), immagine della pagina, eventi per pagina e campo | prototipo | In parte: `documents/ocr.py` usa già `image_to_data` (posizioni scartate), `documents/ingest.py` (`phase`, `progress`) | R7 | ok del capo 06/12/2026 |
| F37 | Attestati completi | durata, esito, numero, scadenza; «Dove li metto?» per i documenti generici | prototipo | In parte: `Certificate` (name, date, issuer) in `profiles/sheet.py` | R7 | ok del capo 06/12/2026 |
| F38 | Documento illeggibile | percentuale letta e consigli per una foto migliore | prototipo | No | R7 | ok del capo 06/12/2026 |
| F39 | Modifica sul posto | segno «inserito a mano» sul campo cambiato, Annulla (F17) | C125 | In parte: `PUT /profiles/{id}/contacts`, `PUT …/sheet/{section}/items/{index}` | R7 | ok del capo 06/12/2026 |
| F40 | Primo avvio senza AI | lettura deterministica del CV, poi scelta dell'AI; senza AI ricerca per data e distanza | C8 | In parte: `profiles/imports/` | T13, R7 | ok del capo 06/12/2026 |
| F41 | AI consigliata dalla memoria | legge la RAM con le API di sistema (ctypes), nessuna dipendenza | C33 | No | R7 | ok del capo 06/12/2026 |
| F42 | Preferenze per altri profili | giorni in ufficio, fuso massimo, paesi, dove si lavora in regola, tipi di assunzione, soglia partita IVA, livello, tirocinio e graduate, valuta e cambio | S11, C31, C32, C83, C84 | In parte: `work_modes`, `salary_unit` | R7 (+ criteri F5 in R9) | ok del capo 06/12/2026 |
| F43 | CV: editor completo | sezioni progetti, volontariato, pubblicazioni, interessi, referenze, patenti, personalizzate; QCER; azioni AI per campo; modello a due colonne; 1–2 pagine; TXT; Duplica/Elimina versioni; ATS un clic | prototipo | In parte: `cv/` (ats, docx, render, tailor, fidelity, keywords, quality, enrich, translate, refresh), `cv/settings.py::CvSettings` | R6 | ok del capo 06/12/2026 |
| F44 | «Rendi più concreto» chiede | il ruolo `rafforza_cv` chiede il numero e scrive solo con la risposta, fonte «risposta tua» | C35 | In parte: `cv/enrich.py`, `api/routes/cv_studio.py`, `roles/rafforza_cv/` | R6 | ok del capo 06/12/2026 |
| F45 | Agenzie complete | iscrizione, referente, richiamo ogni 2 settimane, missioni | C119 | In parte: `jobs/data/agencies.yaml`, `agencies_excluded` | R8 | ok del capo 06/12/2026 |
| F46 | «Chi conosco qui» | import del CSV delle connessioni LinkedIn, solo sul PC, abbinato per azienda | C86, C122 | In parte: `contacts/crm.py`, `api/routes/contacts_crm.py` (contatti noti dell'azienda) | T15, R8 | ok del capo 06/12/2026 |
| F47 | Mappe dei moduli ATS | InRecruiting, Greenhouse, Lever, SmartRecruiters, Workday, Zucchetti | C120 | In parte: `applications/forms/agent.py`, `jobs/sources/ats/detect.py` | R8 | ok del capo 06/12/2026 |
| F48 | Ctrl K ampliato | sezioni con sinonimi, pagine recenti, date in parole | C26, #39 | In parte: `quicksearch/index.py` (FTS5, migrazione 0086) | R2 | ok del capo 06/12/2026 |
| F49 | Centro «Avvisi» e «Da sistemare» | un elenco calcolato: fonti in errore, chiavi rifiutate, fatti da confermare, bozze ferme, errori degli agenti, connettori fermi, stati §12 (C90) | C28, #42, C90 | In parte: `dashboard/service.py`, `notifications/`, `agent_errors/` | R2 (interfaccia), backend in R4 | ok del capo 06/12/2026 |
| F50 | Leggibilità e tastiera | «Dimensione del testo» e scorciatoie a un tasto spegnibili, per utente | C3, C97 | No | R9 | ok del capo 06/12/2026 |
| F51 | Registro delle modifiche | ogni impostazione cambiata con Annulla per voce, esportazione e importazione | BACKEND-NUOVO, scelta 13 | No | R9 | ok del capo 06/12/2026 |
| F52 | Impostazioni di sistema | avvio con Windows, conferma alla chiusura, blocco automatico della cassaforte, backup automatico, esportazione di tutti i dati, cancellazione dei soli dati di ricerca | BACKEND-NUOVO | In parte: backup e ripristino (`core/backup.py`, T6 Manutenzione); il resto no | T6, R9 | ok del capo 06/12/2026 |
| F53 | Chiavi separate con DPAPI | chiavi di fonti e AI e tabella dei segnaposto in un livello sbloccato all'avvio, che il blocco non chiude; `ai/runner.py` e `core/keys.get_key` non alzano più `VaultLocked` | S1, C6 | In parte: DPAPI per la chiave della cassaforte (`core/keyguard.py`), `PiiMap` (`privacy/pseudonymize.py`) | R9; scelta D | ok del capo 06/12/2026 |
| F54 | Spesa AI per provider | stima del mese dall'uso tipico per ruolo; controllo «sotto la spesa del mese»; al tetto il modello sul PC solo se c'è | S9, C18, C40, C41 | In parte: `monthly_budget_eur`, `auto_ai_monthly_cap_eur` (`ai/models.py`) | R9 | ok del capo 06/12/2026 |
| F55 | Registro degli invii al cloud | `pii_count` e `subject` in `AiCall`; «testo / testo e immagine» nelle conferme | C91 | No: `AiCall` non ha questi campi (`ai/models.py:64`) | R9 | ok del capo 06/12/2026 |
| F56 | Impara un sito | eventi in tempo reale, pausa con domanda, notifica e numero su Fonti, stato della sessione cifrato, passi di accesso nelle istruzioni di lettura, contatore CAPTCHA, riconoscimento dell'accesso (C2), «Rifai accesso», «Dimentica credenziali» | prototipo, C2, C69 | In parte: `jobs/recipe_learn.py`, `site_survey.py`, `recipe.py`, `recipe_repair.py`, `jobs/render.py` (Playwright), `core/vault.py` | R9 | ok del capo 06/12/2026 |
| F57 | Indeed eccezione | data dell'accettazione con la fonte, etichetta, Spegni | S7, C39 | No | R9 | ok del capo 06/12/2026 |
| F58 | Fonti remote spiegate | motivo dello scarto per fonte | S12, C117 | No | R9 | ok del capo 06/12/2026 |
| F59 | Adzuna solo conteggio | nessun limite del piano finché non è verificato | C118 | Sì: `core/keys.record_use` da `jobs/sources/adzuna.py` | R9 (solo testo) | ok del capo 06/12/2026 |
| F60 | Togliere InfoJobs | da spec, catalogo, avvisi email, testi | C92 | In corso: **PR #138 aperta** (05/12/2026) | PR #138; scelta B | ok del capo 06/12/2026 |
| F61 | Esperimenti A/B spenti | predefinito da `True` a `False`, solo in Avanzate | S6, C44 | Sì, da cambiare: `experiments_enabled = True` (`settings/models.py:58`) | R9 | ok del capo 06/12/2026 |
| F62 | Spontanee: tetto 5 | predefinito da 15 a 5 | #48 | Sì, da cambiare: `spont_daily_cap = 15` (`settings/models.py:51`) | R8 | ok del capo 06/12/2026 |
| F63 | Tragitti | auto, bici, piedi; mezzi pubblici secondo la scelta F | S8, C37, C38 | **Sì, più di quanto dice il prototipo:** OSRM (`commute/routing.py`) e mezzi da Transitous (`commute/transit.py`, piano fonti-mappa F1, PR #124) | fonti-mappa F1; scelta F | ok del capo 06/12/2026 |
| F64 | Confronto, spontanee, agenzie nell'interfaccia | tornano nelle pagine | S4, C42 | Sì: `api/routes/job_compare.py` (T4), `companies/`, `jobs/data/agencies.yaml` | T4, R4, R8 | ok del capo 06/12/2026 |
| F65 | Admin: Annulla | ultima modifica di un utente annullabile | Blocco B | In parte: `PATCH /users/{user_id}` | R10 | ok del capo 06/12/2026 |

**F56 nella versione costruita (R9d PR3, 07/12/2026, decisioni di Carlo).** Disposizione: diario di lettura, istruzioni e anteprima finale al posto delle tre colonne del prototipo (il sito vero è nella finestra del browser, non serve disegnarlo). Rotte aggiunte: `learn/pause`, `learn/step` («Avanti un passo»), `learn/review` («Rivedi»), `learn/correct` («Correggi a mano»: solo selettori, mai l'indirizzo di partenza, mai l'AI; la pagina di accesso resta quella data dall'utente o nello stesso dominio registrabile, altrimenti si chiede conferma con l'indirizzo intero). Campi nuovi: `session_expires` (il cookie con scadenza che scade per primo; vuoto = «finché non chiudi la sessione»), `captchas_30d` (dal registro `Audit`, 0 se manca) e `recipe` (le istruzioni imparate, per rivederle e correggerle). «Dimentica la sessione»: conferma sul posto, senza toast con «Annulla».

**Voci del prototipo non previste in F56** (il backend non fa quelle domande o la voce non serve):
- *Interruttore «Salva le credenziali nella cassaforte»*: non c'è. I cookie stanno sempre nella cassaforte chiusa e le password non si salvano mai.
- *Domande sul banner dei cookie, sulla scelta della lista A/B, sul campo «reparto o luogo», su «seguo 3 pagine?»*: il backend non le fa; restano solo accesso, CAPTCHA, cassaforte chiusa, dominio diverso, costo e «riprova».
- *Colonne «Il sito» e «Dati estratti» in diretta*: non ci sono; i dati arrivano solo nell'anteprima finale.
- *Scelta della frequenza nel piede dell'anteprima*: resta nella riga della fonte (la conferma ha solo `accept`).
- *Pulsante «Apri la pagina di accesso» / «Apri la finestra del CAPTCHA»*: la finestra del browser controllato si apre da sola dal backend; un pulsante che non fa nulla non entra.
- *Voce nella campanella delle notifiche*: fatta in R10(a) (07/12/2026), in «Da fare tu», gruppo «Fonti e chiavi»: una voce per fonte che aspetta una risposta o un'anteprima, e sparisce da sola alla risposta. Resta anche il numero giallo sulla voce «Annunci» della barra laterale.
- *Colonna «Contratto» dell'anteprima*: **non prevista**. `ListFields` (`jobs/recipe.py`) legge solo titolo, link, azienda, luogo, data e stipendio, con `extra="forbid"`: un campo nuovo cambierebbe il formato delle istruzioni già salvate e il lavoro di lettura (`jobs/site_learning.py`). Le colonne vere dell'anteprima sono Titolo, Azienda (se la legge), Luogo e Data.

**Conteggio:** 65 funzioni. **No** (da costruire): 21 (F1, F3, F4, F8, F9, F10, F13, F15, F16, F17, F19, F22,
F25, F26, F38, F41, F50, F51, F55, F57, F58). **In parte** (base esistente, pezzo nuovo): 36. **Sì** (si collega o
si cambia solo un valore): 7 (F18, F29, F59, F61, F62, F63, F64). **In corso:** 1 (F60, PR #138). Collegate a una
tappa o a un piano esistente: 10 (T2 F29, T3 F12, T4 F64, T5 F18 e F30, T6 F52, T13 F40, T15 F46, fonti-mappa F1
F63, PR #138 F60).

## 5. Scelte del capo

### 5.0 Decisioni (05–06/12/2026)

Il capo ha risposto alle scelte qui sotto; queste righe prevalgono sul testo delle opzioni. Tutte le 65 funzioni del
§4 hanno l'ok del capo del 06/12/2026.

| Scelta | Decisione | Data |
|---|---|---|
| A Invii | «Candidatura veloce» chiede sempre «Confermi l'invio?» (PR #133). Interruttore «Da solo» in Impostazioni › Candidature, **spento di serie**: con «Da solo» acceso l'agente invia al massimo 3 al giorno, sopra il voto minimo; invio diretto, decisione del capo del 07/12/2026 (nessuna finestra per annullare). Le spontanee in modalità C restano automatiche. Sostituisce l'«invio del tutto automatico» di S5 (annotato in `CRITICA-AGENTI.md`). | 06/12/2026 |
| B InfoJobs | Tolto (PR #138). | 05/12/2026 |
| C Valutazione | Soglia salvata come voto, di serie **7**; «sopra la soglia» = `vote ≥ soglia`. Punti dei 4 livelli dal prototipo (`LVV`), con i predefiniti che cambiano il punteggio di oggi al massimo di ±5. | 06/12/2026 |
| D DPAPI | In R9, con revisione di sicurezza dedicata, prove rosse sui segreti, niente segreti in log, backup o `AiCall`. | 06/12/2026 |
| E Spec principale | Le 26 voci si portano nello spec principale, tranne E8; E3, E11 ed E13 secondo D, A e C. | 06/12/2026 |
| F Mezzi pubblici | Si tiene Transitous (PR #124); al servizio va solo la posizione arrotondata al centro del comune e l'app lo dice. Sostituisce S8. | 06/12/2026 |
| G, H, J | Come consigliato (G1, H1, J1). | 06/12/2026 |

### 5.1 Le opzioni presentate

Ogni scelta ha una consigliata (**C**). Le scelte S1–S17 del 05/12/2026 restano valide salvo dove sono in conflitto.

**A. Invio delle candidature.** Due decisioni del capo dello stesso giorno sono in conflitto:
- sessione «Ridisegno grafico» (S5, S14, `CRITICA-AGENTI.md`): l'agente invia **da solo**, al massimo 3 al giorno,
  punteggio minimo 75, aziende escluse, avviso e Annulla, stop su CAPTCHA, dati da confermare e documenti d'identità;
- sessione di progettazione (Carlo, collaudo C0d, **PR #133** unita il 05/12/2026; `docs/idee/quaderno.md`
  «Collaudo di Carlo: decisioni del capo»; spec §8.1 e §8.4): «Candidatura veloce» apre l'anteprima completa e chiede
  «Confermi l'invio?», «Conferma» è l'unico passo che invia; «Con approvazione» invariata; solo le **spontanee in
  modalità C** sono automatiche.

| Opzione | Cosa vuol dire |
|---|---|
| A1 | Solo la regola della PR #133: niente invio automatico per gli annunci; resta automatico solo per le spontanee C. |
| **A2 (C)** | Tutte e due, separate: il **clic** su «Candidatura veloce» apre sempre l'anteprima e chiede «Confermi l'invio?» (PR #133, nessun invio da un clic che non ha mostrato il materiale, errore 734); l'**agente** può inviare da solo solo se l'utente sceglie «Da solo» in Impostazioni › Candidature, con i limiti di S5/S14 scritti nei valori di serie (oggi `None`, F21), invio diretto, decisione del capo del 07/12/2026 (F22). Predefinita «Dopo il mio ok» finché il capo non accende «Da solo» a mano. |
| A3 | Come S5: predefinita «Da solo» per tutti gli invii, anche il clic. Contraddice l'errore 734 e la PR #133. |

**B. InfoJobs Italia.** Chiuso a fine 2025 (C92, rilevato il 05/12/2026 nel blocco C; voce del quaderno «Riordino
grafico: cose aperte», 05/12/2026). **B1 (C):** unire la PR #138 già aperta prima di R4, con la data «decisione del
05/12/2026» nello spec principale §7.1. B2: aspettare R9. B3: tenerlo come «via avviso email» (inutile: il portale
non esiste più).

**C. Voto, soglia e punti dei livelli.**
- C1 Punti per livello: **C1a (C)** i valori del prototipo (`LVV` in `index.src.html`), con i predefiniti scelti in
  modo che il punteggio di oggi non cambi più di ±5 per i criteri già esistenti (stipendio, distanza, contratto,
  turni, tetto requisito 50); C1b valori di oggi riportati sui livelli e nuovi criteri a «Poco»; C1c nessun livello,
  pesi numerici liberi.
- C2 Rapporto soglia–voto. Oggi la soglia è 70 (`score_threshold`); col voto arrotondato un annuncio da 65 mostra
  «7» ma è sotto la soglia 70. **C2a (C)** la soglia si salva come voto e «sopra la soglia» vuol dire `vote ≥
  soglia`: quello che l'utente vede è quello che conta; C2b voto = parte intera (`floor(score/10)`), soglia 70 = voto
  7 esatto, ma 100 è l'unico 10; C2c lasciare il punteggio come fonte e accettare la discrepanza.
- C3 Soglia di serie: **voto 7** (C) oppure 6 (il Registro del prototipo mostra 70 → 65, C116).

**D. Chiavi con DPAPI (S1).** La scelta del livello separato è già fatta; si chiede l'ok sui requisiti.
**D1 (C):** in R9, con: revisione di sicurezza dedicata (agente `revisore-pr` con incarico solo sui segreti, oltre
alla revisione normale); prove rosse prima del codice (chiave in chiaro nei log, nei backup, in `AiCall`, nelle
risposte API, nel Monitor e nelle eccezioni: tutte devono fallire); backup che contengono solo il blob DPAPI, mai la
chiave in chiaro; la tabella dei segnaposto resta cifrata con una chiave sua; su Linux file 600 come oggi; password
dei portali e documenti d'identità restano nella cassaforte che si chiude. D2: rimandare a dopo R10 e intanto
blocco automatico predefinito «Mai».

**E. Voci di `SPEC-DA-AGGIORNARE.md` che cambiano una regola dello spec principale** (righe di `rg` = spec del
rifacimento grafico: si aggiornano con R1 senza scelta). Per ognuna: E-n · regola che cambia · consigliata.

| # | Sezione | Cambio | C |
|---|---|---|---|
| E1 | §10 Impostazioni | Gruppo «Leggibilità e tastiera»; sottomenu come colonna a sinistra | portare |
| E2 | §6.5 Preferenze | Salvataggio automatico con Annulla, senza barra «Salva» (S13) | portare |
| E3 | §9 Sicurezza | Chiavi in livello DPAPI separato; nessuna password al primo avvio | secondo D |
| E4 | §9 Privacy | Elenco vero dei dati sostituiti; aziende, date, comune e mansioni partono come sono | portare (è la verità di oggi) |
| E5 | §4 Primo avvio | 4 passi, CV letto senza AI, «Lo faccio dopo» senza punteggi | portare |
| E6 | §6 CV, fedeltà | Dato da confermare = segnaposto solo nell'editor; «Rendi più concreto» chiede | portare |
| E7 | §8.5 Colloquio | Risposte stimate vuote con «Usa la stima» | portare |
| E8 | §7 Tragitti | «Solo auto, bici, piedi; mezzi: non ancora» (S8) | **non** portare così: vedi F |
| E9 | §7.1 Fonti | Indeed eccezione dichiarata; agenzie tra le fonti; remote sempre accese con spiegazione; Adzuna senza limite; InfoJobs tolto | portare (InfoJobs secondo B) |
| E10 | §5 Spesa AI | Tetto per provider, tetto automatico, stima del mese, al tetto modello sul PC solo se c'è | portare |
| E11 | §8.4 Invio | Modalità «Da solo / Dopo il mio ok / A mano» | secondo A |
| E12 | Analisi dei risultati §3 | Esperimenti A/B in Avanzate, spenti | portare |
| E13 | §7.3 Soglia | Predefinito 70 o 65 | secondo C3 |
| E14 | §12 Stati | Stati nuovi: nessuna AI, tetto raggiunto, modello sul PC assente, posta scollegata | portare |
| E15 | Funzioni tenute | Confronto, spontanee, agenzie tornano; STAR+R, ESCO, LinkedIn, corsi caso per caso | portare; STAR+R in Banca risposte, ESCO in Preferenze, LinkedIn in Profilo › Suggerimenti |
| E16 | Intestazione e barra di stato | Un solo centro «Avvisi»; attività solo nella barra di stato | portare |
| E17 | Annunci | «Candidati» crea la bozza e resta; «Salva» interruttore; «Migliori vicino a casa» | portare |
| E18 | Candidature | «Segnata come inviata»; oggetto e lettera in sola lettura dopo «Compilo» | portare |
| E19 | Ricerca | «Ferma» e «Rimanda di un'ora»; mansioni del profilo come chip | portare |
| E20 | Profilo | Modifica sul posto con «inserito a mano»; sezione «Suggerimenti» | portare |
| E21 | Apprendimento dei siti | «Apri la pagina di accesso», riconoscimento dell'accesso; lessico «istruzioni di lettura» | portare |
| E22 | Nomi | «soglia» ovunque; «Copia dell'annuncio»; «Salvati» | portare |
| E23 | Candidature, «Aggiungi» | Link, testo, foto, candidatura fatta fuori; segnalibro in Impostazioni › Fonti | portare |
| E24 | Preferenze | «Dove vuoi lavorare» prima voce; remoto ed estero; livello; tirocinio; partita IVA; valuta | portare |
| E25 | Aziende e Contatti | Agenzie con iscrizione e richiamo; «Chi conosco qui»; recensioni | portare |
| E26 | Colloquio, Offerta, Valutazione | Tipo di colloquio; «Rispetto al mercato»; criteri «Dove si lavora» e «Livello diverso»; limite d'età; WhatsApp da solo non è truffa | portare |

**F. Mezzi pubblici.** S8 diceva «mezzi pubblici: non ancora», ma dopo la scelta è stata unita la PR #124
(fonti-mappa F1): tempi dei mezzi da Transitous con soli centroidi dei comuni a 3 decimali, cache di 90 giorni, la
stima «dai km in auto» non si mostra. **F1 (C):** tenere Transitous e scrivere nello spec §7 «auto, bici, piedi e
mezzi (Transitous, solo centri dei comuni)»; F2: spegnerlo per rispettare S8 alla lettera.

**G. Pagine senza tappa nell'elenco.** **G1 (C):** Preferenze in R7, Aziende e Contatti in R8, Collegamenti in R9,
`/errori` dentro Admin in R10. G2: una tappa a parte dopo R9.

**H. Rotte rinominate.** **H1 (C):** `/statistiche`, sezioni nuove di Impostazioni e sottopagine di Candidature con
rinvio dai vecchi indirizzi (segnalibri e link nelle notifiche già inviate restano validi). H2: tenere i nomi di oggi.

**J. Resoconto settimanale.** La pagina è tolta. **J1 (C):** tolta solo l'interfaccia; `insights/weekly.py` resta per
la Statistiche e l'Assistente. J2: togliere anche il calcolo.

## 6. Tappe

Solo elenco: il piano (una PR per tappa, registro, incarichi) si scrive dopo le scelte del §5.

| Tappa | Contenuto |
|---|---|
| R0 | Questo spec |
| R1 | `styles/tokens.css`, caratteri copiati con licenza, alias shadcn, `contrasti.mjs` in OKLCH, lint `colori.mjs`, test delle tinte, collegamento di `Collaudo/tema.css` |
| R2 | Guscio: barra laterale a gruppi, testata con data e ora, barra di stato, centro «Avvisi», Ctrl K, «Vai al contenuto», dissolvenza tra le pagine |
| R3 | Componenti base: `Box` con tinta, `Vote/Quadrant`, `VoteThresholdPicker`, `LevelPicker` a 4 livelli, pulsanti, campi, tabelle, toast in basso al centro, finestre, «Ultima modifica · Annulla», movimento delle attese; vetrina `/componenti` |
| R4 | Pannello, Statistiche, Annunci (elenco, dettaglio, mappa, confronto) |
| R5 | Nuova ricerca e ricerche salvate |
| R6 | CV |
| R7 | Profilo (con Suggerimenti, documenti, lettura animata), Preferenze, primo avvio |
| R8 | Candidature, invii, colloqui, offerte, inserimento a mano, Registro CPI, Aziende, Contatti |
| R9 | Impostazioni, Fonti, impara un sito, AI, sicurezza DPAPI, Collegamenti |
| R10 | Monitor, Collaudo (solo grafica), Admin, lint dei colori su tutto, chiusura |

### 6.1 File del frontend per R4–R9 (`frontend/src/`)

| Tappa | Rotte | Componenti e altri file |
|---|---|---|
| R4 | `routes/_layout/index.tsx`, `risultati.tsx` → `statistiche.tsx`, `annunci.tsx`, `annunci_.confronta.tsx` | `components/Dashboard/*`, `components/Insights/*`, `components/Jobs/{JobsView,JobRow,JobDetail,JobDetailPanel,JobFilterBar,JobFilters,JobsMap,CompareView,CommuteLine,DiscardDialog,SimilarJobs,KnownContacts,JobAttachments,TransitSources}.tsx`, `lib/jobMap.ts`, `lib/jobFilters.ts` |
| R5 | `routes/_layout/annunci.tsx` (solo il punto di apertura della finestra) | `components/Jobs/{JobsSearchBar,SavedSearchTabs,SearchButton,SearchStatus,SearchSummary}.tsx`, `searchRun.ts`, `useSearchRun.ts`, nuova `components/Jobs/NewSearch/`, `hooks/useSavedSearches.ts`, `lib/jobFilters.ts` |
| R6 | `routes/_layout/cv.tsx` | `components/CvStudio/*`, `components/Profile/CvAtsCheck.tsx` |
| R7 | `routes/_layout/profilo.tsx`, `preferenze.tsx` | `components/Profile/*` (meno `CvAtsCheck.tsx`), `components/Preferences/*`, `components/Onboarding/*` |
| R8 | `routes/_layout/candidature.tsx`, `offerte.tsx`, `obblighi.tsx`, `aziende.tsx`, `contatti.tsx`, `importa.tsx`, sottopagine nuove | `components/Applications/*`, `components/Offers/*`, `components/Obligations/*`, `components/Companies/*`, `components/Contacts/*`, `components/Jobs/AddJobDialog.tsx`, `components/Settings/ApplicationsSection.tsx` |
| R9 | `routes/_layout/settings*.tsx`, `collegamenti.tsx`, `connettori.tsx` | `components/Settings/*` (meno `ApplicationsSection.tsx`), `components/Sources/*`, `components/Connectors/*` |

**Sovrapposizioni trovate** (da risolvere nel piano):

| File | Tappe | Proposta |
|---|---|---|
| `routes/_layout/annunci.tsx`, `lib/jobFilters.ts`, `Jobs/JobsView.tsx` (apre «Le mie ricerche» e `AddJobDialog`) | R4, R5, R8 | R5 e R8 dopo R4, in sequenza su questi file; R4 lascia in `JobsView` due punti d'aggancio (`onNewSearch`, `onAdd`) |
| `Jobs/JobDetail.tsx`, `Dashboard/TopJobs.tsx` (usano `Applications/useQuickApply.tsx`) | R4, R8 | R4 cambia solo il disegno del pulsante; R8 cambia l'hook e `SendPreviewDialog.tsx` |
| `Profile/CvAtsCheck.tsx` (usato da `cv.tsx`, `profilo.tsx`, `Applications/CvReport.tsx`) | R6, R7, R8 | Lo possiede R6; R7 e R8 non lo modificano |
| `Profile/CvQuality.tsx` (usato da `profilo.tsx` e `Applications/CvReport.tsx`) | R7, R8 | Lo possiede R7 (Suggerimenti); R8 non lo modifica |
| `Settings/SaveFromSite.tsx` (segnalibro, oggi in Generale) | R8, R9 | Lo sposta R9 in Fonti; R8 solo linka |
| Soglia con quadrante (Preferenze e Impostazioni › Valutazione) | R7, R9 | Un solo componente in R3 (`VoteThresholdPicker`) |
| `client/*.gen.ts`, `routeTree.gen.ts` (generati) | tutte quelle con backend o rotte nuove | Mai a mano; si rigenerano dopo ogni `rebase`; le tappe con backend non corrono in parallelo sullo stesso modulo del backend |

Disgiunte davvero: R6 con R9, R7 con R8 (salvo `CvQuality` sopra), R6 con R4. Ordine consigliato: R4 → (R5 ∥ R6 ∥ R7)
→ (R8 ∥ R9).
