# Roadmap e checklist

Stato del progetto in un posto solo, per chi riprende il lavoro: persona o agente AI, con qualunque provider.
Si aggiorna a ogni task (`scripts/prepr.sh` avvisa se cambia il codice ma non questo file).
Com'è fatto il sistema: [`architettura.md`](architettura.md). Regole: [`../AGENTS.md`](../AGENTS.md).

**Ultimo aggiornamento:** 03/12/2026.

## Dove siamo
- **Fatto:**
  - fasi 1–11 e i piani successivi: miglioramento, rifacimento grafico, lavori rimandati, profilo a mano,
    qualità e velocità, avvio senza password;
  - riepilogo per piano in `superpowers/plans/` (registro in fondo a ciascuno).
- **Priorità (decisione dell'utente, 02/12/2026):**
  1. Stabilizzazione: tutti i problemi e gli errori risolti, contratti espliciti tra i moduli. Il piano nasce
     dall'inventario e, una volta approvato, va in `superpowers/plans/`.
  2. Poi si riprendono tutte le tappe T6–T17 del piano
     [Otto funzioni + connettori e carriera](superpowers/plans/2026-11-12-otto-funzioni.md) (T0–T5 unite).
- **Ultimo intervento:**
  - PR #2: l'avvio su Windows ricompila di nuovo l'interfaccia;
  - un file con lo stesso nome a meno delle maiuscole bloccava la build (errore 290);
  - per questo l'accesso automatico non arrivava all'utente.

## Prossimi passi (in ordine)
- [x] Inventario dei problemi: `ottimizzazione/inventario-2026-12-02.md`.
- [ ] Piano [Stabilizzazione e contratti](superpowers/plans/2026-12-02-stabilizzazione.md), approvato il
  02/12/2026, in esecuzione: [x] S1 strumenti, [x] S2 avvio, [x] S3 test, [x] S4 contratti, [x] S5 pulizia
  (PR #13 CI più veloce, #15 E2E robusti e bacheca, #14 pulizia, #16 scanner E2E), [ ] S6 documenti e prova reale
  (documenti fatti, retrospettiva in `ottimizzazione/stabilizzazione.md`; manca la prova a mano dell'utente).
  - Dal 03/12/2026 ogni PR verso `main` passa la verifica su GitHub Actions (`.github/workflows/check.yml`,
    PR #10): `check.sh` senza E2E e 3 giri di E2E, su Linux e su Windows. Si unisce solo con 8 controlli su 8.
    Tutte le verifiche girano in CI, il PC resta libero (AGENTS.md, Ogni task). La PR #12 ha reso stabili gli E2E
    su Windows (errori 314–319); la #15 ne ha corretti altri 103 punti e `scripts/e2e-schemi.sh` li blocca.
  - S6, esito delle voci aggiunte (03/12/2026):
    - prova a mano della bacheca da tastiera, dell'avvio da `Avvia SearchJob.bat` e di una ricerca vera: passi per
      l'utente in [`prove/stabilizzazione.md`](prove/stabilizzazione.md), **da fare**;
    - rossi isolati su Windows, mai su Linux: `ERR_CONNECTION_REFUSED` (`admin.spec.ts:168`, `sign-up.spec.ts:112`) e
      pagina vuota dopo `goto` (`board.spec.ts:90`, `dashboard.spec.ts:213`, `grafica-rimandate.spec.ts:73`). Causa
      comune **provata** dalla traccia (run 47095353350): il Vite di sviluppo rifiuta ogni tanto una connessione
      (`ERR_CONNECTION_REFUSED` su un modulo) e l'app non parte; il meccanismo non è provato (errore 420).
      **Fatto (PR #25):** E2E sull'interfaccia compilata servita dal backend, come l'app vera; da confermare sui
      giri Windows delle PR successive. Osservati anche
      `notes.spec.ts:191` e `user-settings.spec.ts:87` (PR #17), non analizzati;
    - `settings.spec.ts:138` (Windows, PR #24): «App ID» oltre i 5 s con la pagina caricata, osservato. La traccia
      non veniva registrata per `--trace off` in `e2e.sh` (errore 423); accesa ha provato la causa ma appesantiva
      Windows (4 giri rossi su 6), quindi resta spenta e si accende a mano per una diagnosi (errore 424);
    - `test_outreach_respects_send_window` falliva 1 volta su 128 per gli id casuali: test con id fissi (errore 422);
    - pytest è il 76–78 % del job `check.sh` su Windows (263 s): proposta di `pytest-xdist` con i numeri in
      `ottimizzazione/stabilizzazione.md`, **serve l'ok dell'utente** (dipendenza nuova; guadagno per PR 0,3–1 min);
    - privacy e MCP (PR `stab-privacy-mcp`): cellulari `39…` senza `+` mascherati, partite IVA, date e importi non
      più presi per telefoni, `link` dell'annuncio intatto nel server MCP (errori 522, 523, 530, 532);
    - da verificare: nella bacheca il menu «Sposta in…» chiuso cambia stato con le sole frecce in Chrome su Windows?
  - Dopo il merge di S1, nel checkout principale su Windows: `py -3 -I scripts/fine-riga.py` (una volta) porta
    in LF i file estratti prima di `.gitattributes`; senza, biome segna i CRLF.
- [ ] Ripresa del piano «Otto funzioni»: T6 manutenzione del database, T7 aggiornamento con un clic, T8 avvio più
  rapido, T9 sitemap + JSON-LD e Openjobmetis, T10 EURES con ESCO, T11 ATS nuovi e fonti remote, T12 server MCP,
  T13 profilo da LinkedIn/Europass, T14 revisione LinkedIn e ruoli vicini, T15 contatti come CRM, T16 mappa,
  T17 servizi pubblici, avvisi normativi e raccordi CP2021/ATECO.
  - Dal 03/12/2026, su richiesta dell'utente, in parallelo a S6 per corsie di moduli disgiunti (al massimo
    3 PR insieme: la CI ha 20 job): fonti T9 → T10 → T11; MCP T12; sistema T6 → T7 → T8 (T7 e T8 dopo S6,
    toccano `avvia.ps1`); poi T13, T14 (dopo T10), T15, T16, T17. Partite: T9, T10, T11, T12, T13, T14, T15, T16; T6 dopo la PR #14.
    Si prepara in parallelo, si unisce una PR alla volta (ognuna con la sua CI).
- [ ] Fine del piano: `check.sh`, documenti, retrospettiva.

## Debiti noti
Sono tutti nel piano di stabilizzazione, con le prove nell'inventario. Due voci elencate prima non erano
debiti veri:
- i 3 errori mypy in più compaiono solo su Windows (codice specifico per la piattaforma), si correggono in S1;
- il JS iniziale da 733 kB era già stato chiuso dall'utente il 12/11 (`ottimizzazione/velocita-t4.md`).

## Checklist di ogni task
- [ ] Branch da `main` aggiornato; lette la sezione dello spec, la tappa del piano e `ottimizzazione/errori.md`.
- [ ] Test prima del codice, anche con campi vuoti.
- [ ] `scripts/quick.sh` verde (numero dei test annotato).
- [ ] `scripts/prepr.sh`: nessun residuo, tipi non peggiorati.
- [ ] Registro del piano, questa roadmap e, se cambia la struttura, `architettura.md` aggiornati.
- [ ] Errori nuovi in `ottimizzazione/errori.md` con la regola che li evita.
- [ ] PR in italiano, squash su `main`, branch e worktree cancellati, `main` locale = GitHub.
