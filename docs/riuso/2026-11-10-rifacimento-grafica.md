# Riuso per il rifacimento grafico (2026-11-10)

Cosa esiste già (in `third_party/`, in `node_modules/` o online) per rifare l'interfaccia in tema scuro
senza aggiungere dipendenze inutili. Spec collegata: `docs/superpowers/specs/2026-11-10-rifacimento-grafica.md`.

## 1. Sistemi di colore scuri

| Candidato | Cos'è | Verdetto |
|---|---|---|
| **Scala OKLCH di Tailwind 4** (già nel progetto) | Palette `oklch()` con luminosità percettiva uniforme; `index.css` è già scritto così | **Base.** I token nuovi restano in OKLCH: cambiando solo la tinta (`h`) si ottengono le tre direzioni con le stesse luminosità, quindi gli stessi contrasti |
| **Radix Colors** (dark scales, 12 gradini) | Scale scure con gradini 1–2 fondo, 3–5 superfici interattive, 6–8 bordi, 9–10 solidi, 11–12 testo | **Metodo**, non pacchetto: la regola «12 gradini con ruoli fissi» si applica ai nostri token (fondo, 3 superfici, 2 bordi, 3 testi). Non si installa `@radix-ui/colors` (sono CSS statici, 0 benefici rispetto a scrivere 30 variabili) |
| **tweakcn** (temi shadcn) | Generatore di temi shadcn con esportazione `index.css` in OKLCH | **Controllo incrociato**: i nomi delle variabili sono quelli di shadcn che usiamo già (`--background`, `--card`, `--popover`, `--sidebar-*`); un tema esportato da tweakcn può fare da prova di coerenza, ma i valori li fissiamo noi (contrasti calcolati nello spec) |
| `third_party/full-stack-fastapi-template/frontend/src/index.css` | Il tema scuro shadcn di partenza (grigi neutri, bordi a trasparenza `oklch(1 0 0 / 10%)`) | **Da sostituire**: è quello attuale, grigio e senza tinta. Si tiene solo l'idea dei bordi a trasparenza per le righe di tabella |

Contrasti: calcolati con uno script WCAG 2.1 (`tmp/audit/contrasti.mjs`, relativa luminanza sRGB), non a occhio.

## 2. Caratteri

Requisiti: open source (OFL), lettere accentate italiane complete (à è é ì ò ù, maiuscole accentate), **cifre
tabulari** (`font-variant-numeric: tabular-nums` deve avere effetto reale), inclusi nel bundle con `@fontsource*`,
mai da CDN a runtime. Niente Inter da sola (scelta scontata, usata da ogni interfaccia «generata»).

| Carattere | Pacchetto | Pro | Contro |
|---|---|---|---|
| **IBM Plex Sans** (variabile, pesi 100–700) | `@fontsource-variable/ibm-plex-sans` 5.3.0, OFL-1.1, ~2 file woff2 (latin + latin-ext, ≈ 60 KB ciascuno) | Disegno con carattere (terminali squadrati, «a» e «g» riconoscibili) ma sobrio; cifre tabulari vere (`tnum`); accentate complete; larghezza media che tiene bene le tabelle dense; famiglia coerente con un mono | Un po' più larga di Inter: titoli lunghi vanno a capo prima (gestito con `text-wrap: balance`) |
| **IBM Plex Mono** (400, 500) | `@fontsource/ibm-plex-mono` | Stessa famiglia: ID, orari, importi e stati tecnici in mono senza stacco di stile | Solo per dettagli (timestamp «14:32», costi «0,012 €», codici) |
| Source Sans 3 (variabile) | `@fontsource-variable/source-sans-3` | Molto leggibile, stretta, ottima per le tabelle | Meno carattere; alternativa se Plex risultasse «troppo tecnica» |
| Public Sans (variabile) | `@fontsource-variable/public-sans` | Onesta, istituzionale | Più anonima di Plex |
| Inter, Geist, Manrope, DM Sans | — | — | **Scartati**: sono i caratteri delle interfacce generate dall'AI; l'obiettivo è non sembrarlo |

**Scelta consigliata:** IBM Plex Sans (testo e titoli, pesi 400/500/600) + IBM Plex Mono (dettagli numerici).
Caricamento: `import "@fontsource-variable/ibm-plex-sans"` e `import "@fontsource/ibm-plex-mono/500.css"` in
`main.tsx`; Vite copia i woff2 nel bundle. `font-display: swap` è già nei CSS di fontsource; con i caratteri
locali il cambio è istantaneo. Peso totale ≈ 150 KB, una volta sola, in cache.

## 3. Animazioni

| Strumento | Stato | Uso |
|---|---|---|
| **CSS puro** (`transition`, `@keyframes`, `@starting-style`) | gratis | Tutte le transizioni di stato (hover, focus, apertura), le barre di avanzamento (`width` con transizione), i numeri che scorrono (`@property --n` + `counter`, oppure un hook di 20 righe con `requestAnimationFrame`) |
| **tw-animate-css** (già installato, 56 KB sorgente, ~2 KB usati) | presente | `animate-in fade-in slide-in-from-bottom-2 duration-200`, `zoom-in-95` per popover e finestre, `accordion-down`; già usato dai componenti shadcn (dialog, sheet, dropdown) |
| **Comparsa delle liste** | CSS | `animation-delay: calc(var(--i) * 30ms)` con `--i` messo inline per riga, tetto a 8 righe (oltre, niente ritardo): nessuna libreria |
| **View Transitions API** (navigazione tra pagine) | nel browser (Chromium, Safari) | Dissolvenza di 150 ms tra pagine con `document.startViewTransition` nel router; ricaduta: nessuna animazione |
| `motion` (ex framer-motion) | **non installato**, ~35 KB gz per il pacchetto base | **Non serve**: niente layout animations, niente gesture, niente drag con fisica. Si ricorre a `motion` solo se in futuro si vuole animare il riordino delle sezioni del CV (`Reorder`); oggi il drag di `@dnd-kit` basta |
| Lottie, GSAP, sfondi animati | — | **Esclusi** per decisione del proprietario |

`prefers-reduced-motion`: Tailwind 4 ha la variante `motion-reduce:`; in più una regola globale in `index.css`
azzera `animation-duration` e `transition-duration` (0.01 ms) per `@media (prefers-reduced-motion: reduce)`.

## 4. Schemi per gli stati di avanzamento

| Schema | Dove si vede fatto bene | Cosa prendiamo |
|---|---|---|
| **Barra globale in alto** (2 px, sotto l'intestazione) | NProgress, GitHub, YouTube | Un componente di 40 righe legato a `router.subscribe("onBeforeLoad"/"onResolved")` e a `useIsFetching()` di TanStack Query: parte a 0 → 80 % in 600 ms, finisce a 100 % e sparisce. Nessun pacchetto |
| **Skeleton** | shadcn `skeleton.tsx` (già nel progetto) | Si usa **con la forma del contenuto** (titolo, riga, numero) e mai un blocco grigio unico; per le tabelle 5 righe skeleton con le larghezze delle colonne |
| **Indicatore di salvataggio** | Google Docs («Salvataggio…» → «Salvato»), Notion | Testo inline accanto al titolo della sezione: `Salvataggio…` con punto pulsante → `Salvato alle 14:32` in mono muto; errore: `Non salvato · Riprova` |
| **Centro attività** | GitHub Actions, VS Code (barra di stato), il nostro `ActivityButton` | Si tiene `ActivityButton` + `TaskProgress` (esistono) e si promuovono: il pulsante nell'intestazione mostra conteggio e anello di avanzamento; il pannello elenca fasi con nome in italiano, percentuale e tempo stimato |
| **Pulsanti in attesa** | shadcn `loading-button.tsx` (già nel progetto) | Spinner a sinistra, testo al gerundio («Genero…», «Invio…»), larghezza bloccata (`min-w` del testo iniziale) perché non salti |
| **Stati vuoti ed errori** | shadcn `empty.tsx` (già nel progetto), `EmptyState.tsx`, `ErrorComponent.tsx` | Titolo, una riga di spiegazione e **una sola azione**; errori con «Riprova» sempre, e «Dettagli» solo con «Mostra dettagli tecnici» acceso |
| **Avvisi (toast)** | sonner (già nel progetto) | Posizione in basso a destra, durata 4 s, con azione «Annulla»/«Apri» quando ha senso; mai per gli errori che la pagina può mostrare inline |
| `third_party/job-ops` (React) | Tracker con stati | Nulla di grafico da riprendere: componenti chiari ma generici (scaffold Vite) |

## 5. Decisioni

- **Nessuna dipendenza nuova** oltre ai due pacchetti di caratteri (`@fontsource-variable/ibm-plex-sans`,
  `@fontsource/ibm-plex-mono`). `motion` resta fuori.
- Si rimuove `next-themes`/`theme-provider.tsx` (tema chiaro eliminato): una dipendenza in meno.
- Icone: restano `lucide-react` (tratto 1,5 px, dimensioni 16/18/20), mai emoji.
- Grafici: `recharts` resta; i colori delle serie diventano token (`--chart-1…5`) coerenti con la direzione scelta.
