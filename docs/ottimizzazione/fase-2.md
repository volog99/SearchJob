# Retrospettiva token — Fase 2

Misura come nella Fase 1. I token esatti si vedono solo per i subagenti. Per il lavoro diretto valgono
indicatori indiretti:
- chiamate agli strumenti;
- tentativi ripetuti;
- esecuzioni complete;
- output lunghi.

## Milestone A — Fondamenta delle fonti (Task 1–6)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 1 Debito Fase 1 | circa 12 chiamate, 0 subagenti | Un test scritto con `is_unlocked()` invece della proprietà; 2 test esistenti da aggiornare (scritture AI ora solo per l'amministratore) |
| 2 Fonti e `RawJob` | circa 12 chiamate | Migrazione autogenerata con FK senza nome (corretta subito grazie alla regola della Fase 1) |
| 3 IMAP e avvisi email | circa 12 chiamate | Codice scritto prima dei test: compensato con 3 mutazioni, tutte rilevate |
| 4 JSON-LD | circa 6 chiamate | Nessuno |
| 5 Adzuna e Jooble | circa 8 chiamate | I test con `fetch_source` richiedevano un profilo reale (vincolo FK) |
| 6 Deduplica | circa 8 chiamate | 1 correzione della priorità della chiave canonica |
| Chiusura milestone | circa 12 chiamate | `check.sh` fallito subito: gli E2E richiedevano il backend avviato a mano (1 esecuzione persa da circa 1 minuto) |

**Revisione leggera della milestone:** ha trovato 1 problema importante. Una fonte email poteva indicare
l'account email di un altro utente e leggerne la casella. È stato corretto con un test rosso→verde
(`test_other_users_mail_account_not_used`).

### Ottimizzazioni applicate
1. `scripts/check.sh` avvia e ferma da solo il backend su :8000 se non risponde. Niente più esecuzioni E2E
   perse o avvii manuali.
2. Nella skill `searchjob-dev`:
   - checklist "nuova fonte annunci" con i passi esatti (`SourceKind`, `_register_builtin`, `html_text`,
     `search_terms`, `limiter.wait`, `respx`);
   - ricetta per le migrazioni (FK con nome, `server_default`, up→down→up, `alembic check`).
3. Helper condivisi in `jobs/sources/base.py` (`html_text`, `search_terms`) e `fetch_source` in
   `jobs/sources/__init__.py`, così i prossimi adattatori (ATS, Task 7) non ripetono codice.
4. Regola confermata: la revisione leggera a fine milestone vale il costo, perché ha trovato un problema di
   sicurezza tra utenti.
