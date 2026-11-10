# Fase 10 — consumo e ottimizzazioni

## Consumo per blocco
| Blocco | PR | Note |
|---|---|---|
| Mockup | — | 3 tavole nuove («Fase 9–10»): menu a gruppi con Attività, Annunci › Fonti, Collegamenti |
| F — Kit comune e modalità esperta | #80 | 8 `window.confirm` sostituiti con uno script (inserimento dell'hook da correggere a mano nelle firme con parametri destrutturati) |
| G — Menu a gruppi | #81 | Risultati e Offerte come schede con link: nessuna pagina riscritta |
| H — Fonti | #82 | backend e frontend in una PR sola per non lasciare `main` a metà |
| I — Collegamenti | #83 | riuso di MailSection e ConnectorsSection nella pagina nuova |
| J — Tendine | #84 | due componenti comuni (`PresetInput`, `QuickChoices`) per tutte le pagine |
| K — Onboarding | #85 | un passo in più, testi in italiano semplice |

Sessione principale, nessun subagente; un check completo per milestone in background mentre si studia la successiva.

## Sprechi trovati
- **Inserimento automatico di un hook** (F): lo script cercava la prima riga che finisce con `{`, ma nelle firme con
  parametri destrutturati è la riga della firma. Regola: dopo uno script che modifica TSX, `tsc` prima di tutto.
- **Etichette che si sovrappongono** (I): «Indirizzo» e «Indirizzo email» nella stessa pagina; negli E2E
  `getByLabel(..., { exact: true })`.
- **Un comando con un file vuoto** (`wc -l $f` con `$f` vuoto aspetta l'input): mai variabili non controllate nei
  comandi; `test -n "$f" &&` prima.

## Ottimizzazioni applicate
- Checklist del kit comune nella skill `searchjob-dev` (conferme, errori, stati vuoti, interruttori, colori,
  dettagli tecnici, `withExpert` negli E2E).
- Regola n. 150: un solo classificatore per decisione, AI solo al clic.

## Rimandati
- Lingue e patenti modificabili nel Profilo con i cataloghi `lingue`/`patenti`.
- Supporto Formazione e Lavoro spostato dalle Preferenze a Obblighi.
- Salvataggio automatico delle Preferenze (oggi c'è «Salva»).
