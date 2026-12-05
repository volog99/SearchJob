#!/usr/bin/env python3
"""Controlla il registro degli errori: ogni riga di tabella di `docs/ottimizzazione/errori.md` e `errori-*.md` ha
5 colonne, una regola e una gravità della scala ufficiale (Banale, Medio, Grave, Critico).

«Mai più» (E5): la regola di una voce nuova cita un controllo che esiste (stessa nozione di `copertura_errori.py`)
oppure porta il tag «[scritta: motivo]», non ammesso per Grave e Critico. Nuova = il testo dell'errore non è tra le
impronte di `errori-storiche.txt` (le voci del 05/12/2026): il numero non conta, quindi rinumerare non cambia nulla;
riscrivere il testo di una voce storica la rende nuova. L'elenco delle impronte non si allunga.
«Grave e Critico solo con controllo» vale anche per le storiche, salvo `EXCEPTIONS`, che può solo calare.

Come su GitHub, ogni «|» divide le celle, anche dentro `codice`: nel testo si scrive «\\|».
Uso: python3 -I scripts/controlla_errori.py   (Windows: py -3 -I). Esce con 1 e «file:riga: problema» se trova
righe da sistemare. `riunisci_errori.py` usa le stesse funzioni prima di accodare le voci.
"""
import hashlib
import importlib.util
import re
import sys
from itertools import pairwise
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "docs" / "ottimizzazione"
COLUMNS = ["#", "Errore", "Gravità", "Fase/Task", "Regola applicata"]
SCALE = ("Banale", "Medio", "Grave", "Critico")
_SPLIT = re.compile(r"(?<!\\)\|")


BASELINE = "errori-storiche.txt"
# Grave o Critico ancora senza controllo: si toglie e non si aggiunge. ad339404cd4e472a: voce 704, la corregge #101.
EXCEPTIONS = {"ad339404cd4e472a"}
REPORTS = {"errori-mai-piu.md"}  # resoconto, non un file di voci
_WRITTEN = re.compile(r"\[scritta:\s*[^\]\s][^\]]*\]")


def cells(line: str) -> list[str]:
    """Celle di una riga di tabella; «\\|» resta testo («|»)."""
    row = line.strip().removeprefix("|")
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [c.strip().replace("\\|", "|") for c in _SPLIT.split(row)]


def _separator(cols: list[str]) -> bool:
    """Riga «|---|:--:|» della tabella: almeno un «-» e celle fatte solo di «-», «:» e spazi (una riga tutta vuota
    non lo è)."""
    text = "".join(cols)
    return "-" in text and set(text) <= set("-: ")


def _problem(cols: list[str]) -> str | None:
    if len(cols) < len(COLUMNS):
        return f"{len(cols)} colonne invece di {len(COLUMNS)}: manca {', '.join(COLUMNS[len(cols):])}"
    if len(cols) > len(COLUMNS):
        return (f"{len(cols)} colonne invece di {len(COLUMNS)}: un «|» nel testo, anche dentro `codice`, "
                "si scrive «\\|»")
    # 5 celle per caso, ma un «|» ha spezzato un `codice`: due celle vicine con backtick dispari (un backtick
    # legittimo da solo in una cella non basta)
    odd = [c.count("`") % 2 == 1 for c in cols]
    if any(a and b for a, b in pairwise(odd)):
        return "un «|» dentro `codice` divide la cella: si scrive «\\|»"
    _, error, severity, _, rule = cols
    if not error:
        return "errore vuoto"
    if severity not in SCALE:
        return f"gravità «{severity}» fuori scala: usa {', '.join(SCALE)}"
    if not rule:
        return "regola applicata vuota: scrivi la regola che evita di ripetere l'errore"
    return None


def check(paths: list[Path]) -> list[str]:
    """Problemi delle righe di tabella, come «file:riga: problema»; lista vuota se è tutto in ordine."""
    problems = []
    for path in paths:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip().startswith("|"):
                continue
            cols = cells(line)
            if _separator(cols):
                continue
            if cols[0] == "#":
                found = None if cols == COLUMNS else f"intestazione diversa da «| {' | '.join(COLUMNS)} |»"
            else:
                found = _problem(cols)
            if found:
                problems.append(f"{path}:{n}: {found}")
    return problems


def fingerprint(error: str) -> str:
    """Impronta del testo dell'errore: spazi e maiuscole non contano."""
    return hashlib.sha256(" ".join(error.split()).casefold().encode("utf-8")).hexdigest()[:16]


def _coverage():
    """`copertura_errori.py`, caricato solo qui: a sua volta carica questo file."""
    spec = importlib.util.spec_from_file_location("copertura_errori", Path(__file__).with_name("copertura_errori.py"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_new(paths: list[Path]) -> list[str]:
    """Voci nuove (e Grave o Critico anche storiche) senza un controllo, come «file:riga: problema e come si sistema». Le impronte storiche stanno
    nella cartella del file; se mancano, ogni voce è nuova."""
    problems, repo = [], None
    for path in paths:
        baseline = path.parent / BASELINE
        old = set(baseline.read_text(encoding="utf-8").split()) if baseline.is_file() else set()
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            cols = cells(line) if line.strip().startswith("|") else []
            if len(cols) != len(COLUMNS) or cols[2] not in SCALE:
                continue
            severity, rule, mark = cols[2], cols[4], fingerprint(cols[1])
            serious = severity in ("Grave", "Critico")
            if mark in (EXCEPTIONS if serious else old):
                continue
            repo = repo or _coverage().Repo()
            if repo.controls(rule) or (not serious and _WRITTEN.search(rule)):
                continue
            fix = ("cita nella regola il controllo che la ferma (test, regola di lint, hook, script di check.sh o "
                   "della CI), con il percorso di un file che esiste in questo branch")
            fix += (f"; una voce {severity} deve avere un controllo" if serious
                    else ", oppure aggiungi in fondo alla regola «[scritta: motivo]»")
            problems.append(f"{path}:{n}: voce {'senza' if mark in old else 'nuova senza'} controllo: {fix}")
    return problems


def registry_files(folder: Path = FOLDER) -> list[Path]:
    """`errori.md` (se c'è) e i file per tappa `errori-*.md`."""
    main = [folder / "errori.md"] if (folder / "errori.md").exists() else []
    return main + sorted(p for p in folder.glob("errori-*.md") if p.name not in REPORTS)


def main(folder: Path = FOLDER) -> int:
    files = registry_files(folder)
    problems = check(files) or check_new(files)
    sys.stderr.writelines(p + "\n" for p in problems)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
