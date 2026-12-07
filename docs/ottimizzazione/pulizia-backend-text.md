# Pulizia 4a: `cv/text.py::render_txt`

Misure con `uvx radon cc -s` e `wc -l`; comportamento identico, fissato prima da
`backend/tests/cv/test_txt_docx_caratterizzazione.py` (uscita esatta, sezioni nascoste, privacy, scheda vuota).

| Funzione | Grado prima | Grado dopo | Righe del file prima | dopo |
|---|---|---|---|---|
| `render_txt` | E (33) | B (6) | 41 | 50 |

La catena di `if/elif` è diventata una tabella `_SECTIONS` (sezione -> titolo e righe) più `_work_lines` e `_section`.
Il grado massimo del file è B (6).
