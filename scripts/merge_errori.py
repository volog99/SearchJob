#!/usr/bin/env python3
"""Risolve il conflitto tipico di docs/ottimizzazione/errori.md dopo `git merge main`.

Tiene le righe di main e mette in fondo le nostre, rinumerate dopo il numero più alto.
Uso: python3 -I scripts/merge_errori.py   (poi `git add docs/ottimizzazione/errori.md`)
"""
import re
import sys
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "docs" / "ottimizzazione" / "errori.md"
text = path.read_text(encoding="utf-8")
block = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)
while (m := block.search(text)):
    ours, theirs = m.group(1), m.group(2)
    before = text[:m.start()] + theirs
    top = max((int(n) for n in re.findall(r"^\| (\d+) \|", before, re.M)), default=0)
    lines = [ln for ln in ours.splitlines(keepends=True) if ln.strip()]
    renumbered = [re.sub(r"^\| \d+ \|", f"| {top + 1 + i} |", ln) for i, ln in enumerate(lines)]
    text = before + "".join(renumbered) + text[m.end():]
path.write_text(text, encoding="utf-8")
print("errori.md: conflitti risolti", file=sys.stderr)
