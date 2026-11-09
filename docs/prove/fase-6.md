# Prove reali della Fase 6 (Contatti e Appunti)

Prova del 2026-11-09 via API, sul server locale avviato (`fastapi run`, database di sviluppo).

| Passo | Risultato |
|---|---|
| Contatto inserito a mano con il solo telefono | 200, telefono normalizzato in `+39…`, nessuna scadenza |
| Promemoria per oggi | 200, compare in «Da fare oggi» della Dashboard |
| Filtro «Con promemoria» | il contatto compare |
| Appunti: salvataggio con versione | 200, versione incrementata |
| Appunti: secondo salvataggio con versione vecchia | 409 con il testo attuale (nessuna perdita) |
| Collegamento del testo al contatto | 200, stato «ok», visibile dalla scheda del contatto |
| Contatto cancellato | collegamento sparito, testo degli appunti intatto |

## Non provato con dati reali
- **Contatti presi dagli annunci:** l'importazione manuale richiede un provider AI, assente in questo ambiente.
  Il flusso è coperto dai test con provider finto (`tests/contacts/test_ingest.py`).
- **«Scrivi email» con invio vero:** richiede una casella SMTP. La procedura è la stessa delle spontanee
  (`docs/prove/fase-5.md`): prima un invio di prova verso un indirizzo tuo.
- **Interfaccia nel browser:** coperta dagli E2E (`frontend/tests/contacts.spec.ts`, `notes.spec.ts`).
