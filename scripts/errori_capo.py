#!/usr/bin/env python3
"""File per il capo: `docs/capo/errori-e-soluzioni.md`, generato dal registro degli errori (nessuna AI).

Legge `errori.md` e gli `errori-*.md` ancora da riunire; indice per gravità e per area (le categorie di
`categorie-errori.json`, che raggruppano gli errori ripetuti), poi una voce per errore: numero, data, cosa è
successo, regola, controllo che la fa rispettare. Gli agenti non lo leggono (`docs/capo/` è solo per il capo).
Uso: python3 -I scripts/errori_capo.py   (Windows: py -3 -I). Lo chiama anche `riunisci_errori.py`.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs" / "ottimizzazione"
OUT = ROOT / "docs" / "capo" / "errori-e-soluzioni.md"
_spec = importlib.util.spec_from_file_location("controlla_errori", Path(__file__).with_name("controlla_errori.py"))
assert _spec and _spec.loader
controlla = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(controlla)

_DATE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b")
_CONTROL = re.compile(r"Controllo[^`\n]{0,40}`([^`]+)`")
_ANY_PATH = re.compile(r"`([\w./-]+\.(?:py|ts|sh|json|md)(?:::\w+)?)`")
OTHER = "Altre"


def _files(folder: Path) -> list[Path]:
    return sorted(f for f in controlla.registry_files(folder) if f.name not in controlla.REPORTS)


def _rows(files: list[Path]) -> list[list[str]]:
    rows = []
    for p in files:
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line.startswith("|") or re.match(r"^\|\s*(#|-{3,})\s*\|", line):
                continue
            cols = controlla.cells(line)
            if len(cols) == len(controlla.COLUMNS):
                rows.append(cols)
    return rows


def _control(rule: str) -> str:
    if m := _CONTROL.search(rule) or _ANY_PATH.search(rule):
        return f"`{m.group(1)}`"
    return "a mano (scritta nel registro)" if "[scritta" in rule else "a mano"


def build(folder: Path = FOLDER) -> str:
    rows = _rows(_files(folder))
    cat_file = folder / "categorie-errori.json"
    cats = json.loads(cat_file.read_text(encoding="utf-8")) if cat_file.exists() else []
    area_of = {n: c["categoria"] for c in cats for n in c["voci"]}
    areas: dict[str, list[list[str]]] = {}
    for cols in rows:
        area = area_of.get(int(cols[0]), OTHER) if cols[0].isdigit() else OTHER
        areas.setdefault(area, []).append(cols)
    out = ["# Errori e soluzioni", "",
           "File per il capo, generato da `scripts/errori_capo.py` dal registro degli errori: non si modifica a mano.",
           "Gli agenti non lo leggono.", ""]
    if not rows:
        return "\n".join(out + ["Nessun errore registrato.", ""])
    out += ["## Indice per gravità", ""]
    for g in reversed(controlla.SCALE):
        out.append(f"- {g}: {sum(1 for c in rows if c[2] == g)}")
    out += ["", "## Indice per area", ""]
    order = sorted(areas, key=lambda a: (a == OTHER, a))
    out += [f"- {a}: {len(areas[a])}" for a in order]
    for a in order:
        out += ["", f"## {a}", ""]
        for cols in areas[a]:
            date = _DATE.search(cols[1]) or _DATE.search(cols[3]) or _DATE.search(cols[4])
            what = cols[1].replace("\n", " ")
            rule = re.sub(r"\s*\[scritta:[^\]]*\]", "", cols[4]).replace("\n", " ")
            rule, _, tail = rule.partition("Controllo:")  # il controllo scritto nella regola non si ripete
            control = tail.strip().rstrip(".") or _control(cols[4])
            out.append(f"- **{cols[0]}** ({cols[2]}, {date.group(0) if date else 'data non indicata'}) "
                       f"{what.rstrip('.')}. Soluzione: {rule.strip().rstrip('.')}. Controllo: {control}.")
    return "\n".join(out) + "\n"


def write(folder: Path = FOLDER, out: Path = OUT) -> int:
    """Scrive il file e dice quante voci ha."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(folder), encoding="utf-8", newline="\n")
    return len(_rows(_files(folder)))


if __name__ == "__main__":
    sys.stdout.write(f"errori-e-soluzioni.md: {write()} voci\n")
