# SearchJob
Tool personale di ricerca lavoro con AI, eseguito in locale.

- **Avvio:** [`docs/avvio.md`](docs/avvio.md) — `docker compose up -d --build`, poi http://localhost:8000
- Design: [`docs/superpowers/specs/2026-11-08-searchjob-design.md`](docs/superpowers/specs/2026-11-08-searchjob-design.md)
- Piano Fase 1: [`docs/superpowers/plans/2026-11-08-fase-1-profilo-e-prima-candidatura.md`](docs/superpowers/plans/2026-11-08-fase-1-profilo-e-prima-candidatura.md)
- Piano Fase 2: [`docs/superpowers/plans/2026-11-08-fase-2-ricerca-automatica.md`](docs/superpowers/plans/2026-11-08-fase-2-ricerca-automatica.md)
- Piano Fase 3: [`docs/superpowers/plans/2026-11-09-fase-3-candidature-avanzate.md`](docs/superpowers/plans/2026-11-09-fase-3-candidature-avanzate.md)
- Piano Fase 4: [`docs/superpowers/plans/2026-11-09-fase-4-assistente.md`](docs/superpowers/plans/2026-11-09-fase-4-assistente.md)
- Regole di sviluppo: [`CLAUDE.md`](CLAUDE.md) · Riuso open source: [`docs/riuso/`](docs/riuso/2026-11-08-progetti-open-source.md)

Stato: **Fase 4** (sviluppo iniziale completo).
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

Prossimi passi: gli spec aggiuntivi in `docs/superpowers/specs/` (fonti intelligenti, candidature
spontanee, fonti pubbliche e agenzie, CV e colloqui).
