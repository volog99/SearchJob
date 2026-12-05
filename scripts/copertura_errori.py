#!/usr/bin/env python3
"""Copertura del registro degli errori: quante voci hanno una regola che cita un controllo automatico esistente.

«automatico» = la regola cita qualcosa che esiste e gira da sé: un test (file, funzione, fixture autouse), una
regola ruff o biome attiva, un workflow di CI, check.sh, quick.sh, prepr.sh o uno script che chiamano, un hook o un
agente. Gli script lanciati a mano, un conftest.py generico, il codice dell'app, le configurazioni e le skill non
contano: la voce resta «scritta». Nessun LLM.

Uso: py -3 -I scripts/copertura_errori.py [--scritte | --inesistenti] [--file percorso]
"""
import argparse
import importlib.util
import json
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
# Procedure che si lanciano a mano, anche se la CI ne usa una modalità (client.sh --verifica, e2e.sh).
_MANUAL = {"mutate.sh", "commit.sh", "client.sh", "e2e.sh"}
# Avvio dell'app: la CI li esegue per provarli, ma non fanno rispettare regole (come `scripts/windows/`).
_LAUNCHERS = {"avvio.sh", "avvio_passi.py", "setup_env.py"}
_GATES =("scripts/check.sh", "scripts/quick.sh", "scripts/prepr.sh")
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
        # agenti e hook si riconoscono anche solo per nome
        self.named = {Path(f).stem for f in self.files if f.startswith((".claude/agents/", ".claude/hooks/"))}
        self.automatic = self._called()
        pyproject = self._read("backend/pyproject.toml")
        self.ruff, self.ignored = (self._codes(pyproject, key) for key in ("select", "ignore"))
        linter = json.loads(self._read("frontend/biome.json") or "{}").get("linter", {})
        self.biome = {name for group in linter.get("rules", {}).values() if isinstance(group, dict)
                      for name, level in group.items()
                      if (level.get("level") if isinstance(level, dict) else level) != "off"}

    @staticmethod
    def _codes(pyproject: str, key: str) -> set[str]:
        found = re.search(rf"\[tool\.ruff\.lint\][^\[]*?(?:\[[^\]]*\][^\[]*?)*?^{key} = \[(.*?)^\]", pyproject,
                          re.M | re.S)
        return set(re.findall(r'^\s*"([A-Z]+\d*)"', found[1], re.M)) if found else set()

    def _called(self) -> set[str]:
        """Script che girano da sé: i cancelli (CI, check, quick, prepr, hook) e quello che chiamano, a catena."""
        scripts = [f for f in self.files if f.startswith(("scripts/", "frontend/scripts/"))]
        todo = [f for f in self.files
                if f in _GATES or f.startswith((".github/workflows/", ".claude/hooks/", ".githooks/"))]
        # package.json: `bun run build` di check.sh lancia routes.mjs; settings.json registra gli hook
        todo += ["frontend/package.json", ".claude/settings.json"]
        seen = set(todo)
        while todo:
            text = re.sub(r'""".*?"""|<#.*?#>', "", self._read(todo.pop()), flags=re.S)  # una citazione non chiama
            code = "\n".join(ln for ln in text.splitlines()
                             if not ln.lstrip().startswith("#") and "echo " not in ln)
            for f in scripts:
                if f not in seen and re.search(rf"(?<![\w\-]){re.escape(Path(f).name)}(?![\w\-])", code):
                    seen.add(f)
                    todo.append(f)
        return seen

    def _read(self, name: str) -> str:
        path = self.root / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    def _find(self, path: str) -> list[str]:
        """File del repo che finiscono con il percorso citato («jobs/webpolicy.py», «mutate.sh»)."""
        path = path.removeprefix("./")
        return [f for f in self.files if f == path or f.endswith("/" + path)]

    def _is_check(self, f: str, func: str) -> bool:
        if Path(f).name == "conftest.py":
            return bool(func)  # solo «conftest.py::nome»: il file da solo è un contenitore
        if _TEST_FILE.search(f) or f.startswith((".github/workflows/", ".claude/hooks/", ".githooks/")):
            return True
        return (f in self.automatic and Path(f).name not in _MANUAL | _LAUNCHERS
                and not f.startswith("scripts/windows/"))

    def _rule_code(self, token: str) -> bool:
        if not re.fullmatch(r"[A-Z]{1,4}\d{0,4}", token):
            return token in self.biome

        def within(codes: set[str]) -> bool:  # «B» copre «B008»; «B008» non copre «B»
            return any(token == c or re.fullmatch(rf"{c}\d+", token) for c in codes)

        return within(self.ruff) and not within(self.ignored)

    def manual(self, rule: str) -> bool:
        """La regola cita uno script o un conftest che esiste: per una voce «scritta», è solo una procedura."""
        return any(f.startswith(("scripts/", "frontend/scripts/")) or f.endswith("conftest.py")
                   for path, _ in _PATH.findall(rule) for f in self._find(path))

    def controls(self, rule: str) -> list[str]:
        """Controlli esistenti citati nella regola."""
        found = []
        for path, func in _PATH.findall(rule):
            files = [f for f in self._find(path) if self._is_check(f, func)]
            if files and (not func or any(func in self.tests.get(f, ()) for f in files)):
                found.append(f"{path}::{func}" if func else path)
        # le funzioni dopo «file::» sono già giudicate insieme al file
        found += [n for n in _FUNC.findall(_PATH.sub(" ", rule)) if n in self.functions | self.stems]
        found += [t for t in _TICK.findall(rule)
                  if t in self.stems | self.fixtures | self.named or self._rule_code(t)]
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
        out.write(f"Scritte con solo una procedura manuale: {sum(repo.manual(r[4]) for r in written)}\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
