#!/usr/bin/env python3
"""Scarica dal MEF i CSV delle addizionali comunali IRPEF (anno corrente e precedente) in data/fisco/.
I file non si mettono nel repository (licenza non dichiarata). Uso: python3 scripts/fisco_download.py [anno]"""

import sys
import urllib.request
from datetime import date
from pathlib import Path

URL = ("https://www1.finanze.gov.it/finanze2/dipartimentopolitichefiscali/fiscalitalocale/"
       "nuova_addcomirpef/download/download.php?anno={anno}")
OUT = Path(__file__).resolve().parents[1] / "data" / "fisco"


def main() -> None:
    year = int(sys.argv[1]) if len(sys.argv) > 1 else date.today().year
    OUT.mkdir(parents=True, exist_ok=True)
    for y in (year, year - 1):
        with urllib.request.urlopen(URL.format(anno=y), timeout=60) as r:  # noqa: S310 - URL fisso ufficiale
            data = r.read()
        if not data.startswith(b"CODICE_CATASTALE"):
            sys.exit(f"Risposta inattesa per il {y}: formato cambiato?")
        (OUT / f"addcom_{y}.csv").write_bytes(data)
        print(f"{y}: {data.count(b'\n')} righe")


if __name__ == "__main__":
    main()
