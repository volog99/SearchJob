# Roadmap e checklist

Stato del progetto in un posto solo, per chi riprende il lavoro: persona o agente AI, con qualunque provider.
Si aggiorna a ogni task (`scripts/prepr.sh` avvisa se cambia il codice ma non questo file).
Com'è fatto il sistema: [`architettura.md`](architettura.md). Regole: [`../AGENTS.md`](../AGENTS.md).

**Ultimo aggiornamento:** 02/12/2026.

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
- [ ] Inventario dei problemi (tipi, lint, file lunghi, confini tra moduli, test instabili, bundle, documenti).
- [ ] Piano di stabilizzazione a tappe, una PR ciascuna, approvato dall'utente; dentro ci sono i debiti qui sotto e
  i contratti tra moduli.
- [ ] Esecuzione del piano di stabilizzazione e prova reale.
- [ ] Ripresa del piano «Otto funzioni»: T6 manutenzione del database, T7 aggiornamento con un clic, T8 avvio più
  rapido, T9 sitemap + JSON-LD e Openjobmetis, T10 EURES con ESCO, T11 ATS nuovi e fonti remote, T12 server MCP,
  T13 profilo da LinkedIn/Europass, T14 revisione LinkedIn e ruoli vicini, T15 contatti come CRM, T16 mappa,
  T17 servizi pubblici, avvisi normativi e raccordi CP2021/ATECO.
- [ ] Fine del piano: `check.sh`, documenti, retrospettiva.

## Debiti noti
Da sistemare quando si tocca la zona, oppure con una task apposta.
- [ ] **mypy sopra la base:** su `main` 647 errori contro i 644 di `backend/mypy-base.txt`, quindi `prepr.sh` esce
  in rosso anche senza modifiche. Correggere i 3 nuovi o aggiornare la base, decidendo cosa è giusto.
- [ ] **E2E instabili:** alcuni Playwright falliscono a intermittenza; vanno resi stabili prima della Fine del piano.
- [ ] **JS iniziale:** 733 kB contro l'obiettivo di 700 kB (`scripts/misure.sh`).

## Checklist di ogni task
- [ ] Branch da `main` aggiornato; lette la sezione dello spec, la tappa del piano e `ottimizzazione/errori.md`.
- [ ] Test prima del codice, anche con campi vuoti.
- [ ] `scripts/quick.sh` verde (numero dei test annotato).
- [ ] `scripts/prepr.sh`: nessun residuo, tipi non peggiorati.
- [ ] Registro del piano, questa roadmap e, se cambia la struttura, `architettura.md` aggiornati.
- [ ] Errori nuovi in `ottimizzazione/errori.md` con la regola che li evita.
- [ ] PR in italiano, squash su `main`, branch e worktree cancellati, `main` locale = GitHub.
