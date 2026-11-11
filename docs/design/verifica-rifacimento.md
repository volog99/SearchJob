# Rifacimento grafica — verifica finale (M7, 11/11/2026)

Spec: `docs/superpowers/specs/2026-11-10-rifacimento-grafica.md` (§6 disposizioni, §7 anti-«effetto AI», §8 accessibilità).
Ambiente: `scripts/design/start-design.sh --fresh` (API 8010, web 5174, profilo finto «Mario Finti»), un solo Chromium
headless guidato da `scripts/design/screenshot.mjs` e da uno script Playwright di verifica (39 controlli, tutti OK).
Schermate «prima»: `tmp/audit/design-prima/` (fuori dal repo); «dopo» scelte: `docs/design/verifica/` (12 PNG).

## Ogni pagina a 1366 / 900 / 390 px

Colonne: scorrimento orizzontale (`scrollWidth > clientWidth`), testi tagliati senza `title`, errori in console
(esclusi i 500 provocati apposta), altezza della pagina a 1366, segnale «cosa sta succedendo» presente.

| Route | Tavola mockup | 1366 | 900 | 390 | Altezza 1366 | Segnale di stato | Differenze volute rispetto al mockup |
|---|---|---|---|---|---|---|---|
| `/` Pannello | Pannello | ok | ok | ok | 1275 | riquadri numerici, «Da fare oggi» | — (M4) |
| `/annunci` | Annunci | ok | ok | ok | 800 | ricerca in corso con fasi | — (M5) |
| `/risultati` | Annunci | ok | ok | ok | 800 | come Annunci | reindirizza (M5) |
| `/candidature` | Candidature | ok | ok | ok | 800 | colonne della bacheca | — (M5) |
| `/offerte` | Offerte | ok | ok | ok | 800 | vuoto con azione | — (M5) |
| `/aziende` | Aziende | ok | ok | ok | 800 | «Prepara N selezionate» con motivo se spento | tabella → elenco a 390 |
| `/contatti` | Contatti | ok | ok | ok | 800 | 500 → «Riprova» (verificato) | — |
| `/obblighi` | Obblighi | ok | ok | ok | 1104 | «Prossima scadenza» in mono | timeline come elenco a 390 |
| `/profilo` | Profilo, Tel-Profilo | ok | ok | ok | 1930 | completezza «Mancano: …», badge «inserito da te»/«AI» | archivio sotto la scheda a 390 |
| `/cv` | Crea CV | ok | ok | ok | 1044 | `SaveIndicator` accanto all'h1, fasi sotto «Genera PDF e DOCX» | anteprima A4 in scala (340 px a 390) |
| `/preferenze` | Preferenze | ok | ok | ok | 1633 | «Salvataggio…» → «Salvato alle HH:MM», «Annulla modifiche» | niente pulsante «Salva» |
| `/collegamenti` | Collegamenti | ok | ok | ok | 1230 | stato di ogni collegamento | griglia di schede |
| `/connettori` | Connettori | ok | ok | ok | 800 | vuoto con azione | griglia di schede |
| `/settings` | Impostazioni | ok | ok | ok | 920 | voce attiva `aria-current="page"` | «Scegli file» con nome accanto |
| `/settings/sicurezza` | Impostazioni | ok | ok | ok | 1432 | stato della cassaforte | — |
| `/settings/ai` | Impostazioni | ok | ok | ok | 3741 | livello scelto, ruoli configurati | lunga perché elenca i ruoli |
| `/settings/ricerca` | Impostazioni | ok | ok | ok | 2045 | — | — |
| `/admin` Utenti | Utenti | ok | ok | ok | 800 | 500 → «Riprova» (verificato) | tabella 44 px → elenco a 390 |
| `/errori` | Errori | ok | ok | ok | 800 | filtro segmentato, 500 → «Riprova» → vuoto «Nessun errore registrato.» | — |
| `/componenti` | — | ok | ok | ok | — | catalogo (M2) | — |

Stati vuoti (`screenshot.mjs --vuoto` su /profilo, /cv, /preferenze, /contatti, /obblighi, /aziende): 12 schermate,
nessuna da guardare. Pieno: 47 schermate su 20 route × 2 finestre, nessuna da guardare.

## Flussi verificati con Playwright (39 controlli OK)

- Preferenze: senza modifiche «Annulla modifiche» è spento e non c'è «Salva»; una modifica accende «Annulla modifiche»,
  mostra «Salvato alle HH:MM» e fa una sola PUT; «Annulla modifiche» ripristina l'ultimo valore salvato senza PUT;
  con il server in errore compare «Riprova», che rimanda e salva; un valore vuoto si salva e dopo il ricarico resta vuoto.
- Crea CV a 390: nessuno scorrimento, anteprima A4 ridotta (340 px), indicatore di salvataggio nell'intestazione,
  pulsante «Genera PDF e DOCX»; a 1366 editor a sinistra e anteprima a destra.
- Errori / Utenti / Contatti con 500: messaggio in italiano e «Riprova» che ricarica.
- Console senza errori su tutte le route (esclusi gli HTTP 500 provocati).

## Grep anti-AI (§7)

| Controllo | Risultato |
|---|---|
| `gradient` fuori dal client generato | 1, solo lo scorrimento dello skeleton (`index.css:267`) |
| `backdrop-blur` / `blur-` | 0 |
| `shadow-[` | 0 |
| `shadow-xl` / `shadow-2xl` | 0 |
| emoji decorative (`U+1F300–1FAFF`, ✨, ⭐) | 0 |
| «Nessun dato» / «Inserisci qui» / «Benvenut» | 0 segnaposto (4 frasi concrete «Nessun dato del profilo viene da…», «Nessun dato va all'AI…») |
| `--radius-*` distinti | 3 ruoli (4 / 6 / 10 px) |

Gli stessi grep vivono in `frontend/tests/unit/anti-ai.test.ts`, così la regola resta.
Contrasti: `node scripts/design/contrasti.mjs` → tutte le coppie «ok» (AA).

## Lista di controllo §7 e §8

- [x] Superfici piatte in tre livelli, nessun gradiente di colore, nessun bagliore
- [x] Riquadri numerici con etichetta + numero + variazione; icone solo dove hanno significato
- [x] Icone `lucide-react`, niente emoji; badge «AI» con icona e colore AI
- [x] Testi concreti con il passo successivo negli stati vuoti e di errore
- [x] Ombre solo sui livelli sovrapposti; raggi per ruolo
- [x] Focus visibile 2 px con offset su controlli, righe cliccabili e linguette
- [x] Contrasto AA (`contrasti.mjs`), colori di stato sempre con icona o testo
- [x] Tastiera: Esc chiude pannelli e cassetto, frecce nelle linguette (E2E M4/M5)
- [x] `prefers-reduced-motion` globale (`index.css`, con `!important` protetto da Biome) e `motion-reduce:`
- [x] 390 px: nessuno scorrimento orizzontale su tutte le route, tabelle → elenchi, nessun testo tagliato senza `title`
- [x] `aria-live="polite"` sugli indicatori di salvataggio e sulle fasi; `role="status"` sulla barra in basso
- [x] Aree tattili ≥ 40 px (test unitario) e nomi accessibili sui pulsanti icona

## Test

- Unitari: 281 verdi (31 file), tra cui `preferenze-autosave`, `cv-studio` (niente scorrimento a 390), `pagine-m7`
  (vuoto/errore/«Riprova»), `anti-ai`.
- `bun run build` ok; Biome senza errori `lint/` sui file toccati; backend `ruff` + `pytest` 1739 verdi, 20 saltati.
- E2E completa (ambiente `scripts/design/`, 9 blocchi): 185 verdi su 187; rossi preesistenti su `main`: `commute:16`,
  `documents:19`. `dashboard:82` era rosso da M5 (titolo «Annunci proposti» tolto) e ora controlla il filtro;
  `settings:134` è intermittente (radio controllata dal server, componente non toccato) e passa da solo.
- `scripts/check.sh` non eseguito: `bun run lint` riscrive i fine riga di tutto il checkout Windows e `scripts/e2e.sh`
  userebbe la porta 8000 (regola 203); gli stessi controlli sono stati fatti uno per uno sopra.
