# Guida di stile — SearchJob

Stile "sobrio professionale" approvato il 2026-11-09 sul mockup (vedi `Anteprima UI` nello spec
principale). Vale per tutto il frontend; il mockup è il riferimento visivo.

## Principi
- Un solo colore d'accento (blu notte); tutto il resto è neutro caldo.
- Molto spazio, bordi sottili, ombre appena percettibili; nessun gradiente, nessuna emoji come icona.
- Numeri allineati (`tabular-nums`) in tabelle, punteggi e Dashboard.
- Contrasto testo ≥ 4.5:1; aree cliccabili ≥ 44 px.

## Colori (variabili shadcn in `frontend/src/index.css`, tema chiaro)

| Ruolo | Hex | Variabile → valore |
|---|---|---|
| Sfondo pagina | `#FAFAF9` | `--background: oklch(0.985 0.001 106.4)` |
| Superfici (schede, pannelli) | `#FFFFFF` | `--card`, `--popover: oklch(1 0 0)` |
| Testo | `#0F1115` | `--foreground`, `--card-foreground: oklch(0.177 0.009 264.3)` |
| Testo secondario | `#5F6368` | `--muted-foreground: oklch(0.498 0.009 253.9)` |
| Accento | `#1F3A68` | `--primary: oklch(0.353 0.087 260.4)`, `--ring` |
| Accento hover | `#172C50` | (hover di `bg-primary`) `oklch(0.296 0.071 260.5)` |
| Testo su accento | `#FFFFFF` | `--primary-foreground: oklch(1 0 0)` |
| Tinta accento (selezioni, info) | `#EEF1F6` | `--accent: oklch(0.957 0.007 260.7)` |
| Neutro chiaro (hover, secondario) | `#F4F3F0` | `--secondary`, `--muted: oklch(0.964 0.004 91.4)` |
| Bordi | `#E8E6E1` | `--border: oklch(0.925 0.007 88.6)` |
| Bordi dei campi | `#DCD9D3` | `--input: oklch(0.886 0.009 84.6)` |
| Errore / truffa | `#A3271B` su `#FAEBE9` | `--destructive: oklch(0.472 0.162 29.8)` |
| Successo | `#1E6B43` su `#E8F3EC` | — |
| Avviso | `#8A4B0C` su `#FAF1E3` | — |
| Spontanea (etichetta) | `#5B2DB0` su `#F1EAFE` | — |

Il tema scuro resta quello di shadcn finché non viene progettato.

## Tipografia
- **Inter** (variabile, asse `opsz`), unico carattere: `Inter:opsz,wght@14..32,400..700`.
- Titoli: peso 600, `letter-spacing: -0.02em` (h1 `-0.03em`). h1 28 px, h2 18 px, h3 14–15 px.
- Testo: 14 px; secondario 13 px; etichette di tabella 11 px maiuscolo, `letter-spacing: .06em`.
- Numeri grandi della Dashboard: 40 px, peso 600, `tabular-nums`.

## Forme e profondità
- Raggio: schede 14 px, pulsanti e campi 9 px, etichette (chip) a pillola.
- Ombra delle schede: `0 1px 2px rgba(15,17,21,.04), 0 1px 1px rgba(15,17,21,.02)`.
- Pannelli sovrapposti (Appunti, Assistente): `0 8px 24px rgba(15,17,21,.12)`.

## Componenti
- **Intestazione:** fissa in alto, bianco all'86% con sfocatura dello sfondo; marchio quadrato scuro
  "S" + "SearchJob"; voce di menu attiva su fondo `#0F1115` con testo bianco.
- **Pulsante primario:** fondo accento, testo bianco, ombra `0 1px 2px rgba(31,58,104,.25)`;
  hover `#172C50`. **Secondario:** bianco con bordo `#DCD9D3`, hover `#F4F3F0`.
- **Selettori a segmenti** (periodo, filtri): voce attiva su fondo `#0F1115`.
- **Etichette di stato:** testo scuro del colore su fondo chiaro dello stesso colore (tabella sopra).
- **Grafici:** accento per la serie principale, `#B4C0D4` per la serie di confronto, `#C2410C`
  tratteggiato per la terza.
