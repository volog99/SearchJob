# Pulizia 4a: `obligations/journal.py::journal`

Misure con `uvx radon cc -s` e `wc -l`; comportamento identico (stesso ordine delle righe a parità di giorno), fissato
prima da `backend/tests/obligations/test_journal_caratterizzazione.py` (16 righe esatte di uno scenario ricco, periodo vuoto).

| Funzione | Grado prima | Grado dopo | Righe del file prima | dopo |
|---|---|---|---|---|
| `journal` | F (64) | A (1) | 154 | 182 |

`journal` ora compone tre generatori (`_applications_and_replies`, `_job_rows`, `_own_activity_rows`) e ordina.
Grado massimo del file: C (13, `_own_activity_rows`). Le righe crescono di 28 per le firme e i generatori separati.
