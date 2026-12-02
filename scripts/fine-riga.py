"""Porta in LF la copia di lavoro dopo il passaggio a `* text=auto eol=lf` (.gitattributes, 02/12/2026).

Git non riscrive da sé i file già estratti: su Windows con core.autocrlf=true restano CRLF finché non si toccano.
Lo script converte solo i file che hanno LF nell'indice, CRLF su disco e attributo eol=lf, quindi non cambia
contenuti. Uso: `py -3 -I scripts/fine-riga.py [cartella del checkout]`."""

import subprocess
import sys
from pathlib import Path


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True,
                          encoding="utf-8").stdout


def main() -> None:
    top = Path(_git(Path(sys.argv[1] if len(sys.argv) > 1 else "."), "rev-parse", "--show-toplevel").strip())
    edited = set(_git(top, "diff", "--name-only").splitlines())  # modifiche vere: si convertono, non si toccano
    done: list[str] = []
    for line in _git(top, "ls-files", "--eol").splitlines():
        meta, path = line.split("\t", 1)
        index_eol, work_eol = meta.split()[:2]
        if index_eol == "i/lf" and work_eol == "w/crlf" and "eol=lf" in meta:
            file = top / path
            file.write_bytes(file.read_bytes().replace(b"\r\n", b"\n"))
            done.append(path)
    # Contenuto identico all'indice, ma dopo il cambio di attributi git li segna modificati finché non li riaggiunge.
    clean = [p for p in done if p not in edited]
    for i in range(0, len(clean), 200):
        subprocess.run(["git", "-C", str(top), "add", "--", *clean[i:i + 200]], check=False, capture_output=True)
    print(f"fine-riga: {len(done)} file portati in LF ({len(done) - len(clean)} con modifiche tue, non toccate)")


if __name__ == "__main__":
    main()
