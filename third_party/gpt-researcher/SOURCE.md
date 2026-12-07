# gpt-researcher

- Origine: https://github.com/assafelovic/gpt-researcher
- Commit: 38bfe6814ef48dd9b8787b5f851a3c18236848ef 2026-11-28 (file scaricato il 2026-12-07)
- Licenza: Apache-2.0 (file LICENSE, SPDX letto con `gh api`).
- Copiato: solo `gpt_researcher/prompts.py`.
- Usato da: `roles/reputazione_soggetto/system.md` (dalle regole di `generate_report_prompt`, righe ~293-316:
  citazione obbligatoria per ogni affermazione, mai fonti assenti, fonti affidabili e recenti prima), tradotto e
  adattato: citazioni come numeri di prova `fonti: [n]` in JSON invece dei link markdown.
- Analisi: docs/riuso/2026-12-07-ricerca-indagine-online.md (riga «Prompt di report con citazioni in-text»).
