# ruff: noqa: T201  (script a riga di comando)
"""Controllo di `MAPPA.md` (spec pulizia §3): ogni file tracciato del runtime ha una voce, ogni voce descrive almeno
un file che esiste ancora e ha una descrizione. Una voce può essere un file o un modello (`cartella/*.py`,
`cartella/**`): i file nuovi in una cartella già descritta con `**` sono coperti.
Uso: py -3 -I scripts/controlla_mappa.py            AVVISO: stampa i problemi ed esce 0
     py -3 -I scripts/controlla_mappa.py --blocca   esce 1 se c'è un problema
Finché il ridisegno (R10) non chiude le PR in corso non devono rompersi: `check.sh` usa l'avviso (riga `MAPPA_OPZIONI`).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import genera_mappa as gm  # noqa: E402


def check(tracked: list[str], entries: list[tuple[str, str]]) -> list[str]:
    problems: list[str] = []
    runtime = gm.runtime_files(tracked)
    for pattern, desc in entries:
        if not desc.strip():
            problems.append(f"MAPPA.md: descrizione vuota per `{pattern}`")
        if not any(gm.matches(pattern, f) for f in tracked):
            problems.append(f"MAPPA.md: la voce `{pattern}` descrive un file che non esiste")
    for f in runtime:
        if not any(gm.matches(p, f) for p, _ in entries):
            problems.append(f"MAPPA.md: file del runtime senza voce: {f} (aggiungi una riga `- \\`{f}\\` — cosa fa`)")
    return problems


def run(tracked: list[str], entries: list[tuple[str, str]], blocca: bool) -> int:
    """Stampa i problemi; esce 1 solo con `blocca`, altrimenti è un avviso (esce 0)."""
    problems = check(tracked, entries)
    for p in problems:
        print(p)
    if not problems:
        print("MAPPA.md: ogni file del runtime ha la sua voce")
        return 0
    if blocca:
        print(f"{len(problems)} problemi nella mappa del codice")
        return 1
    print(f"AVVISO: {len(problems)} problemi nella mappa del codice (non blocca finché R10 non chiude: --blocca)")
    return 0


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[1]
    mappa = root / "MAPPA.md"
    if not mappa.exists():
        print("MAPPA.md non esiste")
        return 1
    return run(gm.git_tracked(root), gm.parse_entries(mappa.read_text(encoding="utf-8")), "--blocca" in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
