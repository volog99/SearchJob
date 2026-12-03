#!/usr/bin/env python3
"""Chiusura del blocco: riunisce i file `docs/ottimizzazione/errori-<tappa>.md` in `errori.md` e li cancella.

Ogni tappa scrive le sue voci in un file suo (stesse colonne di `errori.md`, numero qualsiasi nella prima cella),
così le PR in parallelo non si contendono la stessa riga. Qui le righe della tabella si accodano in ordine di nome
del file, rinumerate dopo il numero più alto. Le voci scritte solo nella descrizione di una PR si copiano prima in un
file `errori-<tappa>.md`. Uso: python3 -I scripts/riunisci_errori.py   (Windows: py -3 -I)
"""
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "docs" / "ottimizzazione"
_ROW = re.compile(r"^\|[^|]*\|")  # prima cella: il numero
_SKIP = re.compile(r"^\|\s*(#|-{3,})\s*\|")  # intestazione e separatore della tabella


def merge(folder: Path = FOLDER) -> int:
    """Accoda le voci dei file per tappa a `errori.md`, li cancella e dice quante voci ha aggiunto."""
    registry = folder / "errori.md"
    text = registry.read_text(encoding="utf-8")
    top = max((int(n) for n in re.findall(r"^\| (\d+) \|", text, re.M)), default=0)
    tappe = sorted(p for p in folder.glob("errori-*.md"))
    rows = [ln.strip() for p in tappe for ln in p.read_text(encoding="utf-8").splitlines()
            if _ROW.match(ln.strip()) and not _SKIP.match(ln.strip())]
    if rows:
        new = [_ROW.sub(f"| {top + 1 + i} |", ln, count=1) for i, ln in enumerate(rows)]
        registry.write_text(text.rstrip("\n") + "\n" + "\n".join(new) + "\n", encoding="utf-8")
    for p in tappe:
        p.unlink()
    return len(rows)


if __name__ == "__main__":
    n = merge()
    print(f"errori.md: {n} voci aggiunte, file per tappa cancellati", file=sys.stderr)
