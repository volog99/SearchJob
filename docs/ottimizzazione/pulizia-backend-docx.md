# Pulizia 4a: `cv/docx.py::render_docx`

Misure con `uvx radon cc -s` e `wc -l`; comportamento identico, fissato prima da
`backend/tests/cv/test_txt_docx_caratterizzazione.py` (paragrafi e stili esatti, sezioni nascoste, privacy, scheda vuota).

| Funzione | Grado prima | Grado dopo | Righe del file prima | dopo |
|---|---|---|---|---|
| `render_docx` | E (33) | B (10) | 64 | 72 |

Estratti: `_join`, `_section` (titolo + voci, niente se vuote), `_header`, `_work`. Grado massimo del file: B (10).
