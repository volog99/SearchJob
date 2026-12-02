"""Nessun file del repo può differire da un altro solo per le maiuscole.

Su Windows il file system non le distingue: `tsc` fallisce e l'avvio tiene l'interfaccia vecchia (errore 290).
I moduli TypeScript si importano senza estensione, quindi `a.ts` e `A.tsx` sono già uno scontro.
"""

import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}


def _key(path: str) -> str:
    p = Path(path)
    return str(p.with_suffix("") if p.suffix in MODULE_EXT else p).lower()


def test_no_paths_differing_only_by_case() -> None:
    files = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    groups: dict[str, list[str]] = defaultdict(list)
    for f in files:
        groups[_key(f)].append(f)
    clashes = [names for names in groups.values() if len(names) > 1]
    assert clashes == []
