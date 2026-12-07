"""Cartella dei dati dell'utente: `<repo>/data`, oppure `SEARCHJOB_DATA_DIR` se impostata.

Gli E2E (scripts/e2e.sh) la puntano su una cartella temporanea, così una prova automatica non scrive mai nei
dati veri (file caricati, cassaforte, registri). Tutti i percorsi in data/ partono da qui.
"""

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("SEARCHJOB_DATA_DIR") or Path(__file__).resolve().parents[3] / "data")
