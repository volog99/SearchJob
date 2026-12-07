# Pulizia 4a: `ai/runner.py::run_role`

Misure con `uvx radon cc -s` e `wc -l`; comportamento identico (nessun prompt cambiato). Fissato dai 86 test
già esistenti su pseudonimizzazione verso il cloud, politica di destinazione, ritentativi (troncatura, output non
valido, NuExtract), errori del provider (auth, timeout), budget, riserva e profilo vuoto:
`tests/ai/test_runner*.py` e `tests/agent_errors/test_runner_rules.py` (86 passati prima e dopo).
La verifica di fedeltà non è in `run_role` (sta nei chiamanti).

| Funzione | Grado prima | Grado dopo | Righe del file prima | dopo |
|---|---|---|---|---|
| `run_role` | F (84) | C (18) | 597 | 687 |

Estratti: `_plan` (D, 28: scelta catena e prompt), `_gate` (C, 15: budget, adattatore, politica), `_prepare`
(C, 14: pseudonimizzazione e system), `_converse` (C, 11: dialogo e ritentativi), `_provider_failed`, `_finish`.
Stato condiviso in due dataclass (`_Plan`, `_Turn`). Il file cresce di 90 righe (docstring, firme, dataclass);
`model_chain` resta F (41), fuori da questa tappa.
