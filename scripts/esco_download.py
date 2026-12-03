#!/usr/bin/env python3
"""Installa i file ESCO in italiano in data/esco/ (facoltativo: sinonimi dei mestieri e competenze).

Il portale ESCO genera il pacchetto su richiesta, quindi lo scaricamento è un passo manuale:
  1. https://esco.ec.europa.eu/it/use-esco/download → versione più recente, formato CSV, lingua italiano;
  2. python3 scripts/esco_download.py <file.zip scaricato | URL diretto dello zip>

Dallo zip vengono copiati solo occupations_it.csv, skills_it.csv e, per i ruoli vicini (T14),
occupationSkillRelations_it.csv (facoltativo: senza, i ruoli vicini chiedono di reinstallare). Solo libreria standard.

Licenza: ESCO è della Commissione europea e si riusa gratis per qualunque scopo secondo la decisione 2011/833/UE
sul riutilizzo dei documenti della Commissione (FAQ ESCO, verificata il 03/12/2026). Condizioni: citare la fonte
(«Questo servizio usa la classificazione ESCO della Commissione europea», con link a https://ec.europa.eu/esco: è nel
riquadro dei ruoli vicini) e indicare come tali le versioni modificate. Qui i file si copiano senza modifiche.
"""

import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

WANTED = ("occupations_it.csv", "skills_it.csv")
RELATIONS = "occupationSkillRelations_it.csv"
OPTIONAL = {RELATIONS: RELATIONS, "occupationSkillRelations.csv": RELATIONS}  # nome nello zip -> nome salvato
DEST = Path(__file__).resolve().parents[1] / "data" / "esco"


def install(source: str, dest: Path = DEST) -> list[Path]:
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(source)
        if source.startswith(("http://", "https://")):
            archive = Path(tmp) / "esco.zip"
            with urllib.request.urlopen(source, timeout=120) as r, archive.open("wb") as f:  # noqa: S310
                shutil.copyfileobj(r, f)
        dest.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        with zipfile.ZipFile(archive) as z:
            for member in z.namelist():
                name = Path(member).name
                if name in WANTED or name in OPTIONAL:
                    target = dest / OPTIONAL.get(name, name)
                    with z.open(member) as src, target.open("wb") as out:
                        shutil.copyfileobj(src, out)
                    written.append(target)
    missing = set(WANTED) - {p.name for p in written}
    if not missing and RELATIONS not in {p.name for p in written}:
        print(f"attenzione: nello zip manca {RELATIONS}, i ruoli vicini non saranno disponibili")
    if missing:
        raise SystemExit(f"Nello zip mancano: {', '.join(sorted(missing))}. Scegli CSV e lingua italiano.")
    return written


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    for path in install(sys.argv[1]):
        print(f"installato {path}")
