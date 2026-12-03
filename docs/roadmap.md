# Roadmap e checklist

Stato del progetto in un posto solo, per chi riprende il lavoro: persona o agente AI, con qualunque provider.
Si aggiorna a ogni task (`scripts/prepr.sh` avvisa se cambia il codice ma non questo file).
Com'è fatto il sistema: [`architettura.md`](architettura.md). Regole: [`../AGENTS.md`](../AGENTS.md).

**Ultimo aggiornamento:** 03/12/2026.

## Dove siamo
- **Fatto:**
  - fasi 1–11 e i piani successivi: miglioramento, rifacimento grafico, lavori rimandati, profilo a mano,
    qualità e velocità, avvio senza password;
  - piano [Stabilizzazione e contratti](superpowers/plans/2026-12-02-stabilizzazione.md), S1–S6 chiuse il
    03/12/2026 (retrospettiva in `ottimizzazione/stabilizzazione.md`);
  - piano [Otto funzioni + connettori e carriera](superpowers/plans/2026-11-12-otto-funzioni.md), T0–T17 unite
    (T6–T17 il 03/12/2026, PR #17–#33; retrospettiva in `ottimizzazione/otto-funzioni-retrospettiva.md`);
  - riepilogo per piano in `superpowers/plans/` (registro in fondo a ciascuno).
- **Priorità (decisione dell'utente, 02/12/2026):** prima la stabilità, poi tutte le tappe T6–T17. Fatte entrambe
  nel codice; restano le prove a mano dell'utente. Fuori da questo percorso nessuna funzione nuova senza
  richiesta: le idee per dopo sono in [`proposte/2026-12-03-dopo-otto-funzioni.md`](proposte/2026-12-03-dopo-otto-funzioni.md),
  nessuna approvata.
- **Ultimo intervento:**
  - PR #35 «Chiusura del blocco: registro, misure, retrospettiva, proposta» (03/12/2026): registri dei due piani,
    colonna nuova in `ottimizzazione/velocita-sviluppo.md`, retrospettiva, tre regole in `processo-di-lavoro.md` §4,
    proposta per il lavoro nuovo, prove a mano completate con «Sposta in…» e aggiornamento con riavvio;
  - `errori.md` riordinato: il secondo 195 (AiCost, R2) diventa 533, 500–501 prima di 510, ricucite la riga 389
    (andata a capo dentro `newline="\n"`) e la tabella spezzata da una riga vuota.

## Prossimi passi (in ordine)
- [x] Inventario dei problemi: `ottimizzazione/inventario-2026-12-02.md`.
- [x] Stabilizzazione S1–S6: PR #13 CI più veloce, #15 E2E robusti e bacheca, #14 pulizia, #16 scanner E2E,
  #21 chiusura di S5, #24 S6 documenti, #25 E2E sull'interfaccia compilata, #28 ripristino robusto; poi
  #31 test MCP ed E2E connettori non più casuali e #34 privacy nel server MCP.
  - Ogni PR verso `main` passa la verifica su GitHub Actions (`.github/workflows/check.yml`): `check.sh` senza E2E
    e 3 giri di E2E, su Linux e su Windows; si unisce solo con 8 controlli su 8. Il PC resta libero (AGENTS.md).
  - Dopo il merge di S1, nel checkout principale su Windows: `py -3 -I scripts/fine-riga.py` (una volta) porta
    in LF i file estratti prima di `.gitattributes`; senza, biome segna i CRLF.
- [x] Otto funzioni T6–T17: #23 T6, #27 T7, #29 T8, #17 T9, #26 T10, #33 T11, #20 T12, #22 T13, #32 T14,
  #18 T15, #19 T16, #30 T17. Ogni PR dell'app con revisione indipendente del diff in parallelo alla CI.
- [ ] **Fase 6 del processo — prova reale (tocca all'utente):** i passi sono in
  [`prove/stabilizzazione.md`](prove/stabilizzazione.md): 1 avvio da `Avvia SearchJob.bat`, 2 ricerca vera sulle
  fonti attive, 3 bacheca da tastiera e frecce su «Sposta in…» chiuso (in Chrome su Windows possono spostare la
  scheda?), 4 aggiornamento con un clic e riavvio su Windows. Esito nella tabella in fondo al file; ogni difetto
  diventa una voce di `ottimizzazione/errori.md` e una PR.
- [ ] **Poi la proposta** [`proposte/2026-12-03-dopo-otto-funzioni.md`](proposte/2026-12-03-dopo-otto-funzioni.md):
  l'utente sceglie le voci; in cima, file di errori per tappa contro i conflitti, `check.sh` Windows più veloce
  (serve l'ok per `pytest-xdist`) e vista Mappa nel mockup. Nulla parte senza ok.

## Debiti noti
Nessun debito aperto in `errori.md`. Restano da osservare o da decidere, con costo e raccomandazione nella
proposta: rossi E2E casuali su Windows (`settings.spec.ts`, `admin.spec.ts:168`, `notes.spec.ts:191`,
`user-settings.spec.ts:87`), `check.sh` Windows come job più lento (10,7–13,0 min), email codificata `%40` nei link
degli annunci non mascherata dall'MCP (rischio basso), vista Mappa assente dal mockup, EURES e fonti remote spente
di serie.

## Checklist di ogni task
- [ ] Branch da `main` aggiornato; lette la sezione dello spec, la tappa del piano e `ottimizzazione/errori.md`.
- [ ] Test prima del codice, anche con campi vuoti.
- [ ] `scripts/quick.sh` verde (numero dei test annotato).
- [ ] `scripts/prepr.sh`: nessun residuo, tipi non peggiorati.
- [ ] Registro del piano, questa roadmap e, se cambia la struttura, `architettura.md` aggiornati.
- [ ] Errori nuovi in `ottimizzazione/errori.md` con la regola che li evita.
- [ ] PR in italiano, squash su `main`, branch e worktree cancellati, `main` locale = GitHub.
