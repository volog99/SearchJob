# Guida di stile — SearchJob

**Dal 06/12/2026 (R1) i token, i caratteri e le curve sono quelli della variante F** (`frontend/src/styles/tokens.css`, valori in OKLCH; sezione «Variante F» in fondo). Le sezioni «Colori», «Tipografia» e «Animazioni» qui sotto descrivono la direzione A e restano valide solo per ciò che la variante non cambia (griglia, componenti, stati di attesa) finché R2-R10 non riscrivono le pagine. Ambra e verdeacqua non esistono più: il primario è bianco (`--tx` su `--bg`), la voce dell'AI usa `--info`, l'arancio `--acc` è solo la lancetta di una scala. I nomi di shadcn (`--primary`, `--card`...) sono alias in `index.css`.

Lint: `scripts/design/colori.mjs --conta` (nessun colore scritto nei componenti, il numero non cresce), `scripts/design/contrasti.mjs` (coppie della tabella §2.2).

## Principi
- Un solo colore d'azione (ambra); il verdeacqua è la voce dell'AI; i colori di stato hanno sempre icona o testo.
- Profondità con le superfici (fondo → 1 → 2 → 3) e bordi sottili, non con le ombre. Ombra solo su finestre,
  popover, menu e pannelli laterali.
- Densità da strumento usato ogni giorno: righe 44 px, schede con 20 px interni, titolo e contenuto a 12 px.
- L'utente sa sempre cosa sta succedendo: ogni attesa ha un segnale, un testo in italiano e uno stato finale (spec §4).
- Nessun campo obbligatorio: il vuoto è un valore valido e ha il suo stato vuoto con un'azione.

## Colori (direzione A, superata da R1: i valori attuali sono in `frontend/src/styles/tokens.css`)

| Ruolo | Hex | Token |
|---|---|---|
| Fondo | `#141311` | `--background` |
| Superfici 1 / 2 / 3 | `#1B1A17` / `#222120` / `#2A2927` | `--card` / `--surface-2` / `--surface-3` |
| Bordo sottile / forte | `#383631` / `#6B675E` | `--border` / `--border-strong` |
| Testo primario / secondario / muto | `#F2EEE6` / `#B8B2A6` / `#8F8A7E` | `--foreground` / `--foreground-secondary` / `--muted-foreground` |
| Azione (ambra), hover, attivo, tenue | `#E9A83B`, `#F2B856`, `#D9962A`, `#3A2C14` | `--primary`, `--primary-hover`, `--primary-active`, `--primary-soft` |
| Testo su azione | `#1A1206` | `--primary-foreground` |
| AI (tenue) | `#5CC9BE` (`#163431`) | `--ai` (`--ai-soft`) |
| Successo / attenzione / errore / info | `#7FD3A4` / `#F0CF5E` / `#F28B82` / `#8AB4F8` (tenui: `#16301F` / `#3A3110` / `#3D1A17` / `#16243A`) | `--success`, `--warning`, `--destructive`, `--info` (+ `-soft`) |
| Grafici, serie 1 / 2 / 3 | `#BE861C` / `#22A094` / `#9B78D8` | `--chart-1/2/3` |

Contrasto: testo ≥ 4,5:1, testo grande, icone e bordi dei campi ≥ 3:1. Focus: anello primario 2 px, offset 2 px.

## Tipografia
- **Inter** (variabile) per testo e numeri; **Geist Mono** solo per tasti, chiavi, codici e nomi di file (mai date).
  File in `frontend/src/assets/fonts/` (OFL), `@font-face` in `tokens.css`, nel bundle, mai da CDN. La scala nuova è
  `--t-12…--t-44`; quella qui sotto è della direzione A.
- Scala: numero grande 32/36 (600), h1 24/30 (600, `-0.02em`), h2 17/24 (600), h3 15/20 (600), testo 14/20,
  secondario 13/18, etichette 12/16 (500; maiuscolo spaziato `0.04em` solo per intestazioni di tabella e gruppi).
- Pesi 400, 500, 600; mai 700; niente sotto i 12 px. Cifre tabulari ovunque ci sono numeri.
- Date in italiano: «12 ott», «14 nov, 10:30»; «06/11/2026» solo nelle tabelle.

## Spazi, raggi, griglia
- Griglia di 4 px: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Margine di pagina 24 px (16 sul telefono); 32 tra sezioni,
  16 tra schede; moduli: etichetta → campo 6, tra campi 16, tra gruppi 24.
- Raggi per ruolo: chip e badge 4 px, pulsanti, campi e linguette 6 px, schede, finestre e popover 10 px.
- Contenuto `max-width` 1280 px; moduli lunghi 760 px; testo 65ch. Elenco + dettaglio: 7 + 5 colonne da `lg`.
- Barra laterale 240 px; icone (56 px, tooltip) tra `md` e `lg`; cassetto di 300 px sotto `md`.
- Punti di rottura: `sm` 640, `md` 768, `lg` 1024, `xl` 1280. Verifica a **1366×768** e **390×844**.
- Aree tattili ≥ 40 px sul telefono (`touch:`); righe cliccabili 48 px.

## Componenti (spec §3)
- **Pulsanti:** primario (ambra, testo scuro), secondario (superficie 2 + bordo forte), fantasma, distruttivo
  (con conferma), link. Misure 32/36/40 px. Stato **in attesa**: spinner 14 px + gerundio («Salvo…»), larghezza fissa.
  Un solo primario per vista; disabilitato sempre con il motivo (`DisabledHint`).
- **Campi:** etichetta sopra (12/500), aiuto sotto in muto, errore con icona; larghi quanto il dato; salvataggio
  automatico con «Salvato alle 14:32».
- **Schede:** titolo h2 e azione sulla stessa riga, contenuto subito sotto; mai vuote (stato vuoto con azione).
- **Tabelle:** intestazioni 12 px maiuscole mute, righe 44 px, numeri a destra in mono; sotto `md` diventano
  elenchi a due righe. **Badge:** 22 px, raggio 4, tenue + testo colorato + icona o puntino; badge «AI» verdeacqua.
- **Finestre** max 560 px, **pannelli laterali** 480 px (tutto schermo sotto `lg`), Esc chiude, focus intrappolato.
- **Avvisi:** inline con bordo sinistro 3 px e «Riprova»; toast (sonner) in basso a destra, 4 s, un'azione.
- **Intestazione:** selettore del profilo a sinistra; a destra Attività (anello + conteggio), Appunti, Assistente,
  Notifiche. **Barra di stato** in basso (24 px): «Pronto» o l'attività in corso, ultimo salvataggio, connessione.

## Stati di attesa («sai sempre cosa succede», spec §4)
Navigazione → barra globale 2 px; dati → skeleton (dopo 150 ms, almeno 300 ms); salvataggio → «Salvataggio…» /
«Salvato alle 14:32» / «Non salvato · Riprova»; ricerca annunci → scheda in cima con conteggi che crescono;
analisi AI e CV → elenco di fasi con spunte e costo in mono; email → badge «Invio…» e toast «Apri»; rete →
striscia «Senza connessione al server · Riprovo tra 5 s»; cassaforte → schermo di blocco con campo password;
errore di pagina → riquadro con causa e «Riprova». Mai un'attesa senza testo.

Rifinitura (spec 2026-11-11 §4):
- scheletri con la forma del contenuto, mostrati dopo 200 ms e per almeno 400 ms (`Skeleton`, `PageLoading`); con
  SearchJob vivo (E14) hanno la forma della scheda vera e una sola luce che la attraversa con `transform`;
- numeri in colonna sempre con `tabular-nums` (conteggi, importi, punteggi, date in mono);
- passaggi di pagina con `defaultViewTransition` (150 ms), solo con le animazioni «piene» (`html[data-motion]`);
- ogni pagina con dati ha il suo stato d'errore con «Riprova» (`PageError`), mai uno scheletro senza fine;
- tabelle: un solo componente (`DataTable`); sotto la larghezza in cui non entrano diventano un elenco a due righe;
- un solo pulsante primario per vista; il primo Tab porta a «Salta al contenuto».

## Animazioni (spec §5)
Da R1 la curva è `--ease` = `cubic-bezier(.2,0,0,1)` e le durate `--d-fast` 160, `--d-mid` 200, `--d-slow` 240 ms. Elenco della direzione A: `fade-in` 150, `rise` 200, `list-in` 200 + 30 ms a riga (max 8),
`count-up` 600, `bar-fill` 400, `press` 100, `check-pop` 250, `shimmer` 1,6 s, `pulse-dot` 1,2 s, `drawer` 250,
`tab-indicator` 200, cambio pagina 150.

**SearchJob vivo (scelta del capo, 07/12/2026; spec `2026-12-08-searchjob-vivo.md`).** Tre modi su
`html[data-motion]`: «piene», «ridotte» (solo dissolvenze), «spente» (stato finale subito); di partenza sempre «piene»
(scelta del capo, 08/12/2026); `prefers-reduced-motion` produce solo un avviso una tantum, poi decide l'interruttore in Impostazioni → Generale. Ogni animazione da script passa
da `lib/animate.ts`; durate dai token (`--d-enter` 280, `--d-data` 640, `--d-reward` 1000, `--d-ambient` 28 s).
Ogni effetto ha un motivo: cambiamento, avanzamento, premio o gerarchia. Allentamenti «con misura»:
- sfondo animato solo come aura lentissima (≥ 24 s), ferma con «ridotte», fuori vista, a scheda nascosta e dopo 60 s senza input; vetro «finto» (opaco al 92 %, senza
  `backdrop-filter`) su barra in alto, barra laterale e avvisi; vetro vero solo su dialoghi e pannelli a comparsa,
  con l'aura in pausa mentre sono aperti;
- particelle e bagliori solo nei **4 momenti**: risposta positiva, colloquio, prima ricerca del giorno, voto 9–10
  (un momento nuovo chiede l'ok del capo; ogni effetto dichiara nella PR il suo motivo: cambiamento, avanzamento, premio o gerarchia);
- parallasse solo come luce al puntatore e, con il mouse (mai al tocco), inclinazione (≤ 6°) su 3–4 riquadri; mai da sola;
- niente animazioni sulle azioni da tastiera ripetute (palette, scorciatoie, filtri).

## Regole contro l'«effetto AI» (spec §7)
Niente gradienti di colore (solo anello e shimmer), niente bagliori o `blur`, niente ombre gonfie, niente emoji
come icone (solo `lucide-react` 16/18/20 px), niente schede tutte uguali con l'icona nel quadratino colorato,
niente «Benvenuto», «Nessun dato», «Inserisci qui», «✨». Al loro posto: superfici piatte, raggi per ruolo, testi
concreti con il passo successivo («Nessun annuncio ancora. Avvia la prima ricerca: ci vogliono 2–3 minuti»),
orari e importi in mono, «Salvato alle 14:32» invece di una spunta muta.
Eccezioni di SearchJob vivo (07/12/2026): gradienti radiali per aura, alone del premio e luce del puntatore;
`backdrop-filter` solo per il vetro vero di dialoghi e pannelli a comparsa; bagliori solo nei 4 momenti (sopra).
Controllo: `grep -rn "gradient\|shadow-xl\|shadow-2xl\|dark:\|Nessun dato\|Inserisci qui" frontend/src` → 0 fuori
da `skeleton.tsx` e dai file degli effetti elencati nella spec di SearchJob vivo (`Aura`, `CelebrationLayer`, `useTilt`, `Quadrant`).

## Variante F «Scuro preciso» (prototipo; entra nell'app con R1–R10)
Prototipo in `docs/design/prototipo/` (PR 96, allineato all'artefatto dell'utente il 05/12/2026). Token in OKLCH,
file `frontend/src/styles/tokens.css`, lint dei colori e tappe: spec `2026-12-05-ridisegno-variante-f.md` §2. Le
regole della variante sono scritte nel commento «REGOLE GRAFICHE» in cima alla sezione variante F di
`prototipo/preciso.css`; in breve:
- **Tinte per significato**, solo sui riquadri di pagina e mai sulle finestre: ghiaccio = tempo e scadenze, salvia =
  valutazione, sabbia = ricerche e fonti. Catalogo titolo → tinta e controllo automatico in `prototipo/tinte.py`.
- **Arancio = lancetta**, un solo uso: il segno di riferimento su una scala (l'ora, la soglia, il tetto di spesa).
  Mai interruttori, grafici, avanzamento, focus, selezione, stati o link. Selezione: fondo `--s4` e barra a sinistra
  `--tx`; focus: anello 2 px `--tx`; barre dei dati `--tx2`. Unica estensione (07/12/2026): la luce calda dietro il
  quadrante dei voti 9–10 usa `--acc`, perché illumina la lancetta.
- **Bordi** `--edge` circa 1,6:1, senza anello nero né ombra; contorno forte solo su passaggio, focus e selezione.
- **Caratteri dentro l'app** (Inter e Geist Mono, OFL, sottoinsieme latino in `prototipo/fonts/`); Geist Mono solo
  per chiavi, codici e file. Scala 12 / 13 / 14 / 15–16 / 20 / 26 / 44.
- **Spazi** 4/8/12/16/24/32; dal titolo della pagina al contenuto 24 px; larghezze piena o di lettura (760 px).
- **Movimento:** una curva `(.2,0,0,1)`, 160–240 ms, 70 ms tra elementi; dissolvenza di 160 ms tra le pagine; tre modi
  (piene, ridotte, spente) e premi fino a 1000 ms, come in «Animazioni».
- **Voto 1–10 con quadrante** (scelta dell'utente, 05/12/2026): 10 tacche e lancetta arancio; 1–4 spento, 5–6
  chiaro, 7–10 pieno, il 10 con doppio anello.
- **Riduzione** fino al 200 % del browser e «Dimensione del testo» in Impostazioni: sotto 1200 px effettivi la barra
  laterale mostra solo le icone, sotto 900 px elenco e dettaglio vanno uno sopra l'altro.
