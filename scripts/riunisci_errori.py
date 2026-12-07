#!/usr/bin/env python3
"""Chiusura del blocco: riunisce i file `docs/ottimizzazione/errori-<tappa>.md` in `errori.md` e li cancella.

Ogni tappa scrive le sue voci in un file suo (stesse colonne di `errori.md`, numero qualsiasi nella prima cella),
così le PR in parallelo non si contendono la stessa riga. Qui le righe della tabella si accodano in ordine naturale
del nome del file (t2 prima di t10), rinumerate dopo il numero più alto. Le voci scritte solo nella descrizione di una PR si copiano prima in un
file `errori-<tappa>.md`.

Una voce accodata simile a una categoria già coperta da un controllo (`categorie-errori.json`) si segnala come
«RIPETUTO»: la PR di chiusura deve rafforzare quel controllo. La somiglianza è solo testuale: numero di una voce della
categoria citato come precedente («regola 624»), oppure almeno due parole della categoria in errore e regola. Può
segnalare voci che parlano d'altro e perderne di scritte con altre parole: ogni segnalazione si legge prima di agire,
e «0 ripetuti» non prova che non ce ne siano.
Uso: python3 -I scripts/riunisci_errori.py   (Windows: py -3 -I)
"""
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "docs" / "ottimizzazione"
# Stesse regole del controllo in CI (colonne, regola, gravità): il file vicino si carica per percorso, perché con
# `-I` la cartella dello script non è nel percorso degli import.
_spec = importlib.util.spec_from_file_location("controlla_errori", Path(__file__).with_name("controlla_errori.py"))
assert _spec and _spec.loader
controlla = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(controlla)
_ROW = re.compile(r"^\|[^|]*\|")  # prima cella: il numero
_SKIP = re.compile(r"^\|\s*(#|-{3,})\s*\|")  # intestazione e separatore della tabella


CATEGORIES = FOLDER / "categorie-errori.json"
_QUOTED = re.compile(r"(?:ricorrenza (?:della|di)|come (?:la|l'errore|la voce)|regol[ae]|voce|errore) (\d+)")


def categories() -> list[dict]:
    """Categorie coperte da un controllo (da `copertura-errori.md`)."""
    return json.loads(CATEGORIES.read_text(encoding="utf-8"))


def repeated(row: str) -> list[dict]:
    """La categoria coperta a cui la riga somiglia di più, con il motivo; lista vuota se nessuna."""
    cols = controlla.cells(row)
    if len(cols) != len(controlla.COLUMNS):
        return []
    text = f"{cols[1]} {cols[4]}".casefold()
    quoted = {int(n) for n in _QUOTED.findall(text)}
    found = []
    for category in categories():
        numbers = sorted(quoted & set(category["voci"]))
        words = [m[0] for p in category["parole"] if (m := re.search(p, text))]
        if numbers or len(words) >= 2:
            reason = f"cita la voce {numbers[0]}" if numbers else f"parole: {', '.join(words)}"
            found.append((bool(numbers), len(words), {**category, "motivo": reason}))
    return [max(found, key=lambda f: f[:2])[2]] if found else []


def _natural(p: Path) -> list[int | str]:
    """Ordine naturale: `errori-t2` prima di `errori-t10`."""
    return [int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", p.name)]


def _rows(p: Path) -> list[str]:
    lines = (ln.strip() for ln in p.read_text(encoding="utf-8").splitlines())
    return [ln for ln in lines if _ROW.match(ln) and not _SKIP.match(ln)]


def _body(row: str) -> str:
    """La riga senza il numero: serve a riconoscere una voce già riunita."""
    return _ROW.sub("", row, count=1).strip()


def merge(folder: Path = FOLDER) -> int:
    """Accoda le voci dei file per tappa a `errori.md`, li cancella e dice quante voci ha aggiunto.

    `errori.md` si sostituisce in un colpo (file temporaneo e `os.replace`) e i file per tappa si cancellano solo
    dopo; se una cancellazione fallisce, il giro dopo salta le voci già presenti. Un file senza righe di tabella
    riconosciute resta al suo posto, con un avviso. Con righe da sistemare (`controlla_errori.py`) non cambia nulla
    e solleva ValueError con «file:riga: problema»."""
    files = controlla.registry_files(folder)
    if problems := controlla.check(files) or controlla.check_new(files):
        raise ValueError("righe da sistemare prima di riunire:\n" + "\n".join(problems))
    registry = folder / "errori.md"
    text = registry.read_text(encoding="utf-8")
    top = max((int(n) for n in re.findall(r"^\| (\d+) \|", text, re.M)), default=0)
    present = {_body(ln) for ln in text.splitlines() if _ROW.match(ln) and not _SKIP.match(ln)}
    merged, rows = [], []
    for p in sorted((f for f in files if f.name != "errori.md"), key=_natural):
        found = _rows(p)
        if not found:
            print(f"avviso: {p.name} senza righe di tabella riconosciute, lasciato al suo posto", file=sys.stderr)
            continue
        merged.append(p)
        for ln in found:
            if _body(ln) not in present:
                present.add(_body(ln))
                rows.append(ln)
    if rows:
        new = [_ROW.sub(f"| {top + 1 + i} |", ln, count=1) for i, ln in enumerate(rows)]
        tmp = registry.with_name(registry.name + ".tmp")
        try:
            tmp.write_text(text.rstrip("\n") + "\n" + "\n".join(new) + "\n", encoding="utf-8", newline="\n")
            os.replace(tmp, registry)
        finally:
            tmp.unlink(missing_ok=True)
        for ln in new:
            for category in repeated(ln):
                print(f"RIPETUTO: voce {controlla.cells(ln)[0]} simile a «{category['categoria']}» "
                      f"({category['motivo']}): rafforza {', '.join(category['controlli'])}", file=sys.stderr)
    for p in merged:
        p.unlink()
    return len(rows)


if __name__ == "__main__":
    try:
        n = merge()
    except ValueError as exc:
        sys.exit(str(exc))
    print(f"errori.md: {n} voci aggiunte, file per tappa cancellati", file=sys.stderr)
    # File per il capo (`docs/capo/errori-e-soluzioni.md`): si rigenera a ogni chiusura di blocco.
    _capo_spec = importlib.util.spec_from_file_location("errori_capo", Path(__file__).with_name("errori_capo.py"))
    assert _capo_spec and _capo_spec.loader
    capo = importlib.util.module_from_spec(_capo_spec)
    _capo_spec.loader.exec_module(capo)
    sys.stderr.write(f"docs/capo/errori-e-soluzioni.md: {capo.write()} voci\n")
