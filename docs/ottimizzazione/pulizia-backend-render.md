# Pulizia 4a: `cv/render.py::build_context`

Misure con `uvx radon cc -s` (grado e complessità) e `wc -l`; comportamento identico, fissato prima dalla
caratterizzazione `backend/tests/cv/test_context_caratterizzazione.py`.

| Funzione | Grado prima | Grado dopo | Righe del file prima | dopo |
|---|---|---|---|---|
| `build_context` | E (33) | D (23) | 191 | 195 |

Estratti: `_cert` e `_certs` (B, 9); la mappa delle sezioni nascoste è un solo `ctx.update`.
Una scomposizione più spinta avrebbe fatto crescere le righe: ci si ferma qui.
