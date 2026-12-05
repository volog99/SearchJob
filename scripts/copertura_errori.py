#!/usr/bin/env python3
"""Copertura del registro degli errori: quante voci hanno una regola che cita un controllo automatico esistente.

«automatico» = la regola cita un test (file, funzione, fixture autouse), una regola ruff o biome attiva, uno script
di controllo, un hook, un workflow di CI o un agente, e quello citato esiste nel repo. Il codice dell'app, le
configurazioni, le skill e gli script di avvio o di dati non contano: la voce resta «scritta». Nessun LLM.

Uso: py -3 -I scripts/copertura_errori.py [--scritte | --inesistenti] [--file percorso]
"""
import argparse
import importlib.util
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("controlla_errori", Path(__file__).with_name("controlla_errori.py"))
assert _spec and _spec.loader
controlla = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(controlla)

_SKIP_DIRS = {".git", "node_modules", ".venv", "third_party", "worktrees", "dist", "__pycache__"}
# Script che avviano l'app o preparano dati: citarli non fa rispettare una regola.
_NOT_CHECKS = {"avvio.sh", "avvio_passi.py", "build_comuni.py", "esco_download.py", "fisco_download.py",
               "raccordi_istat.py", "setup_env.py", "update_models.py"}
_TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|conftest\.py|[^/]*\.(test|spec|setup)\.tsx?)$")
_EXT = r"(?:py|tsx|ts|sh|ps1|yml|yaml|mjs|js)"
# percorso o nome di file, con «::test» facoltativo; «*», «<…>» e «{…}» sono modelli, non percorsi
_PATH = re.compile(rf"(?<![\w./*<>{{}}\-])((?:[\w.\-\[\]]+/)*[\w.\-\[\]]*\w\.{_EXT})(?![\w*/])(?:::(\w+))?")
_FUNC = re.compile(r"(?<![\w/])(?:::)?(test_\w+)(?!\w|\.\w)")
_TICK = re.compile(r"`([^`]+)`")


class Repo:
    def __init__(self, root: Path = ROOT) -> None:
        self.root = root
        self.files: list[str] = []
        for folder, dirs, names in os.walk(root):
            rel = Path(folder).relative_to(root)
            # «data» si salta solo in cima (dati dell'utente): `jobs/data/` è del progetto
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not (d == "data" and rel == Path())]
            self.files += [(rel / n).as_posix() for n in names]
        self.tests: dict[str, set[str]] = {}  # file di test Python -> funzioni
        self.fixtures: set[str] = set()
        for f in self.files:
            if f.endswith(".py") and _TEST_FILE.search(f):
                text = self._read(f)
                self.tests[f] = set(re.findall(r"^\s*(?:async )?def (\w+)", text, re.M))
                if f.endswith("conftest.py"):
                    # solo nomi composti: «db» in una regola è quasi sempre la variabile, non la fixture
                    found = re.findall(r"autouse=True.*\n(?:@.*\n)*(?:async )?def (\w+)", text)
                    self.fixtures |= {n for n in found if "_" in n}
        self.functions = {n for names in self.tests.values() for n in names if n.startswith("test_")}
        # «italian-text», «test_boundaries»: nome del file di test senza estensione, se non è una parola comune
        stems = (Path(f).name.split(".")[0] for f in self.files if _TEST_FILE.search(f))
        self.stems = {s for s in stems if "-" in s or s.startswith("test_")}
        self.agents = {Path(f).stem for f in self.files if f.startswith(".claude/agents/")}
        ruff = re.search(r"\[tool\.ruff\.lint\].*?^select = \[(.*?)^\]", self._read("backend/pyproject.toml"),
                         re.M | re.S)
        self.ruff = set(re.findall(r'^\s*"([A-Z]+\d*)"', ruff[1], re.M)) if ruff else set()
        self.biome = set(re.findall(r'"([a-z]+[A-Z]\w+)"\s*:', self._read("frontend/biome.json")))

    def _read(self, name: str) -> str:
        path = self.root / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    def _find(self, path: str) -> list[str]:
        """File del repo che finiscono con il percorso citato («jobs/webpolicy.py», «mutate.sh»)."""
        path = path.removeprefix("./")
        return [f for f in self.files if f == path or f.endswith("/" + path)]

    def _is_check(self, f: str) -> bool:
        if _TEST_FILE.search(f) or f.startswith((".github/workflows/", ".claude/hooks/", ".githooks/")):
            return True
        return (f.startswith(("scripts/", "frontend/scripts/")) and not f.startswith("scripts/windows/")
                and Path(f).name not in _NOT_CHECKS)

    def _rule_code(self, token: str) -> bool:
        if not re.fullmatch(r"[A-Z]{1,4}\d{0,4}", token):
            return token in self.biome
        return token in self.ruff or any(re.fullmatch(rf"{c}\d+", token) for c in self.ruff)

    def controls(self, rule: str) -> list[str]:
        """Controlli esistenti citati nella regola."""
        found = []
        for path, func in _PATH.findall(rule):
            files = [f for f in self._find(path) if self._is_check(f)]
            if files and (not func or any(func in self.tests.get(f, ()) for f in files)):
                found.append(f"{path}::{func}" if func else path)
        # le funzioni dopo «file::» sono già giudicate insieme al file
        found += [n for n in _FUNC.findall(_PATH.sub(" ", rule)) if n in self.functions | self.stems]
        found += [t for t in _TICK.findall(rule)
                  if t in self.stems | self.fixtures | self.agents or self._rule_code(t)]
        return found

    def missing(self, rule: str) -> list[str]:
        """Percorsi e test citati che nel repo non ci sono."""
        gone = []
        for path, func in _PATH.findall(rule):
            files = self._find(path)
            # un nome senza cartella conta solo se è un test o uno script: gli altri sono spesso file dei dati
            named = "/" in path or _TEST_FILE.search(path) or path.endswith(".sh")
            if (not files and named) or (func and files and not any(func in self.tests.get(f, ()) for f in files)):
                gone.append(f"{path}::{func}" if func else path)
        gone += [n for n in _FUNC.findall(_PATH.sub(" ", rule)) if n not in self.functions | self.stems]
        return gone


def entries(path: Path) -> list[list[str]]:
    rows = (controlla.cells(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith("|"))
    return [c for c in rows if len(c) == 5 and c[2] in controlla.SCALE]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description="Copertura del registro degli errori")
    parser.add_argument("--file", type=Path, default=root / "docs" / "ottimizzazione" / "errori.md")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--scritte", action="store_true", help="elenca le voci senza controllo")
    mode.add_argument("--inesistenti", action="store_true", help="elenca le citazioni a cose che non esistono")
    args = parser.parse_args(argv)
    out = sys.stdout
    # righe malformate: meglio fermarsi che contarle male
    if problems := controlla.check([args.file]):
        sys.stderr.write("\n".join(problems) + "\n")
        return 1
    repo, rows = Repo(root), entries(args.file)
    written = [r for r in rows if not repo.controls(r[4])]
    if args.scritte:
        for number, error, severity, _, rule in written:
            out.write("|".join(c.replace("|", "\\|") for c in (number, severity, error, rule)) + "\n")
    elif args.inesistenti:
        for r in rows:
            if gone := repo.missing(r[4]):
                out.write(f"{r[0]}|{', '.join(gone)}\n")
    else:
        by = ", ".join(f"{s} {sum(r[2] == s for r in written)}" for s in controlla.SCALE)
        out.write(f"Voci: {len(rows)}\nAutomatiche: {len(rows) - len(written)}\nScritte: {len(written)} ({by})\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
