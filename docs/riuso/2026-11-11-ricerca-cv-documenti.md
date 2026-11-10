# Ricerca di riuso — Fase 11 (CV per i filtri ATS e lettura dei documenti), 11/11/2026

Fatta con tre ricerche: codice attuale, riuso per il CV, riuso per documenti e foto. Licenze controllate sui README;
prima di copiare un file si ricontrolla la sua LICENSE.
**CV**
- **Resume-Matcher** (`third_party/`, Apache-2.0):
  - `services/ats.py`: pesi, `compute_title_match`, `compute_date_consistency`, consigli;
  - `prompts/enrichment.py` e `writing.py`: arricchimento e parole chiave confermate;
  - componenti `ats-score-card`, `sortable-item-list`, `description-points-editor`.
- **Reactive Resume v6** (MIT): logica del controllo del PDF (`ats-pdf/catalog.ts`, `extract.ts`, `score.ts`:
  blocchi che limitano il punteggio, colonne con la fascia vuota verticale), da portare in Python con pdfplumber.
- **career-ops** (MIT): `templates/ats-rules.yml`, competenze in testo e non in chip.
- **ai-job-search** (MIT): `tools/verify_pdf.py` (testo richiesto nel PDF, date con trattini non ASCII).
- **dnd-kit:** `@dnd-kit/sortable` (MIT), da aggiungere a `@dnd-kit/core`.
- **Solo idee:** OpenResume (AGPL), il suo algoritmo di rilettura.

**Documenti**

| Pezzo | Licenza | Note |
|---|---|---|
| pypdfium2 | Apache/BSD | ~3 MB |
| pdfplumber | MIT | |
| opencv-python-headless | Apache | ~50 MB |
| pi-heif | BSD, libheif LGPL | non pillow-heif: incorpora x265, che è GPL |
| striprtf | BSD | |
| stdlib `email`/`zipfile` | | |
| LibreOffice | MPL | facoltativo, se c'è |
| qwen3-vl via Ollama | Apache | facoltativo |

- **Solo idee:** Paperless-ngx (GPL), le sue regole di riconoscimento.
- **Scartati:** antiword e catdoc (GPL), PyMuPDF (AGPL), Docling (pesante, al massimo un extra facoltativo più
  avanti).

