#!/usr/bin/env python3
"""Classifica i siti di `catalog/user_sites.yaml` (spec estrazione locale §3, tappa E1), senza AI.

Scrive `esito` e `verificato_il` nell'elenco e il rapporto `docs/fonti/<giorno>-classificazione.md`.
Rete vera: robots.txt rispettato, 1 richiesta ogni 2 s per dominio, portali vietati mai letti. Nessun sito si attiva.
La logica sta in `backend/searchjob/jobs/site_survey.py` (testata); qui solo l'avvio. Uso, dalla cartella backend:
  uv run python ../scripts/classifica_fonti.py              # tutti i siti
  uv run python ../scripts/classifica_fonti.py indeed jooble   # solo questi id: rapporto <giorno>-classificazione-parziale.md
"""

import sys
from datetime import date
from pathlib import Path

from searchjob.catalog import save_user_sites, user_sites
from searchjob.jobs import site_survey

REPORTS = Path(__file__).resolve().parents[1] / "docs" / "fonti"


def main(only: list[str]) -> int:
    day = date.today().isoformat()
    sites = user_sites()
    chosen = [s for s in sites if not only or s.id in only]
    total = len(chosen)

    done = [0]

    def progress(row: site_survey.SurveyRow) -> None:
        done[0] += 1
        print(f"{done[0]}/{total} {row.site.id}: {row.kind or '—'} {row.reason}", flush=True)  # noqa: T201

    with site_survey.make_client() as client:
        rows = site_survey.survey(chosen, client, progress=progress)
    save_user_sites(site_survey.apply_outcomes(sites, rows, day))
    REPORTS.mkdir(parents=True, exist_ok=True)
    # un giro parziale non sovrascrive il rapporto completo: va in un file a parte
    out = REPORTS / f"{day}-classificazione{'-parziale' if only else ''}.md"
    out.write_text(site_survey.report(rows, day), encoding="utf-8", newline="\n")
    print(f"Rapporto: {out}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
