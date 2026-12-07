"""Cartella dei dati dell'utente: `<repo>/data`, oppure `SEARCHJOB_DATA_DIR` se impostata.

Gli E2E (scripts/e2e.sh) la puntano su una cartella temporanea, così una prova automatica non scrive mai nei
dati veri (file caricati, cassaforte, registri). Tutti i percorsi in data/ partono da qui.
"""

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("SEARCHJOB_DATA_DIR") or Path(__file__).resolve().parents[3] / "data")

# Decisione del capo del 07/12/2026: l'esportazione automatica è in chiaro e non finisce in cartelle sincronizzate.
_SYNCED = ("onedrive", "dropbox", "google drive", "googledrive", "il mio drive", "my drive", "icloud", "nextcloud",
           "desktop", "scrivania", "documents", "documenti")


def is_synced(path: Path) -> bool:
    """Vero se il percorso sta in una cartella sincronizzata o che di solito lo è (Desktop, Documenti, OneDrive…)."""
    real = path.resolve()
    if any(part.casefold().startswith(_SYNCED) for part in real.parts):
        return True
    roots = (os.environ.get(k) for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"))
    return any(root and real.is_relative_to(Path(root).resolve()) for root in roots)
