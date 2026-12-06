# SearchJob
Tool personale di ricerca lavoro con AI, eseguito in locale.

Ideato e creato da **Volodymyr Ryzhuk**. Copyright © 2026 Volodymyr Ryzhuk, licenza [AGPL-3.0](LICENSE);
autori in [`AUTHORS`](AUTHORS).

- **Avvio:** su Windows doppio clic su `Avvia SearchJob.bat`, oppure Docker. Istruzioni in
  [`docs/avvio.md`](docs/avvio.md); poi http://localhost:8000.
- **Stato e prossimi passi:** [`docs/roadmap.md`](docs/roadmap.md) · **Com'è fatto:** [`docs/architettura.md`](docs/architettura.md)
- **Design:** [`docs/superpowers/specs/2026-11-08-searchjob-design.md`](docs/superpowers/specs/2026-11-08-searchjob-design.md)
  · piani con registro in [`docs/superpowers/plans/`](docs/superpowers/plans/)
- **Regole per chi sviluppa (persone e agenti AI):** [`AGENTS.md`](AGENTS.md) · Riuso open source:
  [`docs/riuso/`](docs/riuso/2026-11-08-progetti-open-source.md)
- **Licenza:** SearchJob è distribuito con licenza AGPL-3.0 (testo in [`LICENSE`](LICENSE)).
  Non sono coperti dall'AGPL e restano sotto i termini dei rispettivi autori la cartella `third_party/` e le parti
  adattate da job-ops, autoply, JobRadar e job-radar-agent in questi file:
  - job-ops: `backend/searchjob/jobs/sources/ats/workday.py`, `roles/smistatore/system.md`,
    `roles/valutatore/system.md`;
  - autoply: `backend/searchjob/applications/forms/fields.py`;
  - JobRadar: `backend/searchjob/jobs/sources/adzuna.py`, `backend/searchjob/jobs/sources/jooble.py`,
    `backend/searchjob/jobs/sources/email_alert.py`, `backend/searchjob/jobs/dedup.py`;
  - job-radar-agent: `backend/searchjob/jobs/sources/email_alert.py`.

Funzioni principali, per fase (le fasi successive alla 5 sono nella roadmap e nei piani):
- Fase 1: profili, documenti, scheda, controlli, preferenze, CV, annuncio incollato con punteggio,
  candidatura veloce via email.
- Fase 2: ricerca automatica giornaliera, che prende gli annunci da:
  - avvisi email dei portali (IMAP);
  - Adzuna e Jooble;
  - pagine aziendali con JSON-LD;
  - siti di selezione (InRecruiting, Greenhouse, Lever, Workday, SmartRecruiters, Personio).

  Gli annunci vengono poi deduplicati e valutati a lotti. Fanno parte della fase anche la scoperta di
  nuove fonti, l'anti-truffa, l'apprendimento dagli scarti e le lacune con i corsi.
- Fase 3: candidature sui moduli dei siti aziendali e ATS con Playwright (si ferma sempre quando non è
  sicuro), risposte delle aziende lette in automatico, solleciti con un clic, `.ics` e preparazione del
  colloquio, notifiche e riepilogo settimanale, impostazioni di soglia, frequenze e limiti.

- Fase 4:
  - assistente in chat su ogni pagina: consulta i tuoi dati in sola lettura e propone azioni che confermi tu;
  - simulazione dei colloqui con valutazione di ogni risposta;
  - connettori MCP e plugin dichiarativi, con una pagina per gestirli e usarli;
  - modalità sviluppatore: l'assistente modifica l'app in una copia separata, con test obbligatori e
    «Applica» sempre manuale.

- Fase 5:
  - annunci affidabili: nuove regole anti-truffa, annunci fantasma, requisiti bloccanti, netto mensile
    offline, CCNL e minimi, trasparenza salariale (D.Lgs. 96/2026);
  - fonti intelligenti: «Trova fonti» senza AI, ricette di lettura imparate una volta, endpoint pubblici,
    contatti degli annunci, recensioni dei siti, esportazione Excel/CSV;
  - concorsi pubblici (inPA, Gazzetta Ufficiale), agenzie per il lavoro, promemoria SFL, categorie protette
    cifrate;
  - CV e colloqui: parole chiave senza forzature, qualità del CV, CV in inglese, clausola privacy, storie
    STAR;
  - candidature spontanee alle aziende del settore, con tetto giornaliero e regola dei 6 mesi;
  - analisi dei risultati con esperimenti A/B e proposte;
  - Dashboard come pagina iniziale.

Stato e prossimi passi: [`docs/roadmap.md`](docs/roadmap.md).
