"""Controlli della copia personale (spec pulizia §2), usati da `scripts/versione-personale.sh`.

1. Manifest: i file che il codice del runtime usa (percorsi in `.bat` e `.ps1`, import fra gli script, percorsi
   costruiti in Python da `Path(__file__)`, file dello script di build del frontend) sono nell'elenco della copia,
   o fra i «facoltativi» del manifest con il motivo.
2. Nomi estranei: progetti e autori terzi, ricavati da `third_party/` (cartelle, LICENSE, SOURCE.md), dalle tabelle e
   dai link di `docs/riuso/` e dalle righe «Adattato da»; esclusi i nomi delle dipendenze (lock di uv e bun,
   `package.json`), le librerie copiate in `frontend/src/vendor/` e gli «ammessi» del manifest. Nella copia: zero.

Uso: pulizia_controlli.py controlla --sorgente DIR --copia DIR
     pulizia_controlli.py nomi --sorgente DIR        (elenco dei nomi ricavati, con l'origine)
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path, PurePosixPath

from pulizia_copia import INDEX, list_files, load_manifest

OWN = {"searchjob", "volog99", "volodymyr ryzhuk"}
GITHUB = re.compile(r"github\.com/([A-Za-z0-9][\w.-]*)/([A-Za-z0-9][\w.-]*)")
ADAPTED = re.compile(r"[Aa]dattat[oa] da\s+([^\s/,(:`]+)")
AUTHOR = re.compile(r"(?:©|\(c\)|Copyright(?:\s+\(c\)|\s+©)?)\s*(?:\d{4}(?:\s*[-–,]\s*\d{4})*,?\s*)?(?:by\s+)?"
                    r"([A-ZÀ-ɏЀ-ӿ][^\n,;()<>\[\]{}]{2,60})")
ORIG_AUTHOR = re.compile(r"Author(?: of original)?:\s*([A-Z][^\n.,;()]{2,60})")
RIUSO_ROW = re.compile(r"^\|\s*\*\*([^*|]+)\*\*\s*(?:\(([^)|]+)\))?", re.M)
TEXT_SUFFIXES = (".py", ".md", ".ts", ".tsx", ".js", ".mjs", ".yaml", ".yml", ".j2", ".css", ".txt", ".toml", ".json",
                 ".ps1", ".bat", ".html", ".ini", ".cfg")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _clean_name(raw: str) -> str:
    name = re.sub(r"\s+(All rights reserved|and contributors|et al)\b.*$", "", raw.strip(), flags=re.I)
    return name.strip(" .*`'\"").removesuffix(".git")


def dependencies(src: Path) -> set[str]:
    deps = {m.lower() for m in re.findall(r'^name = "([^"]+)"', _read(src / "backend" / "uv.lock"), re.M)}
    package = json.loads(_read(src / "frontend" / "package.json") or "{}")
    for key in ("dependencies", "devDependencies"):
        for dep in package.get(key, {}):
            deps |= {dep.lower(), *dep.lower().lstrip("@").split("/")}
    for dep in re.findall(r'"((?:@[\w.-]+/)?[\w.-]+)@', _read(src / "frontend" / "bun.lock")):
        deps |= {dep.lower(), *dep.lower().lstrip("@").split("/")}
    vendor = src / "frontend" / "src" / "vendor"
    if vendor.is_dir():
        deps |= {p.name.lower() for p in vendor.iterdir()} | {p.name.lower().split(".")[0] for p in vendor.iterdir()}
    return deps


def foreign_names(src: Path) -> dict[str, str]:
    """Nome → da dove viene. Solo nomi di almeno 4 caratteri che non sono dipendenze né nostri."""
    found: dict[str, str] = {}

    def add(name: str, origin: str) -> None:
        name = _clean_name(name)
        if len(name) >= 4 and re.search(r"[A-Za-zÀ-ӿ]", name) and not re.search(r"[\[\]{}<>@]", name):
            found.setdefault(name, origin)

    third = src / "third_party"
    for project in sorted(third.iterdir()) if third.is_dir() else []:
        add(project.name, "third_party")
        for meta in project.glob("*"):
            if meta.is_file() and meta.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE", "SOURCE")):
                text = _read(meta)
                for match in AUTHOR.finditer(text):
                    add(match.group(1), f"{meta.relative_to(src).as_posix()}")
                for owner, repo in GITHUB.findall(text):
                    add(owner, "third_party/SOURCE")
                    add(repo, "third_party/SOURCE")
    for doc in sorted((src / "docs" / "riuso").glob("*.md")):
        text = _read(doc)
        for name, owner in RIUSO_ROW.findall(text):
            add(name, "docs/riuso")
            add(owner, "docs/riuso")
        for owner, repo in GITHUB.findall(text):
            add(owner, "docs/riuso")
            add(repo, "docs/riuso")
    top = {p.name for p in src.iterdir()}
    for path in src.rglob("*"):
        if "third_party" in path.parts or "node_modules" in path.parts or not path.name.endswith(TEXT_SUFFIXES):
            continue
        for line in _read(path).splitlines():
            if not re.search(r"[Aa]dattat[oa] da|©|Copyright|Author", line):
                continue
            for name in ADAPTED.findall(line):
                if name.split("/")[0] not in top and not name.startswith("."):
                    add(name, "Adattato da")
            for owner, repo in GITHUB.findall(line):
                add(owner, "Adattato da")
                add(repo, "Adattato da")
            for match in [*AUTHOR.finditer(line), *ORIG_AUTHOR.finditer(line)]:
                add(match.group(1), "autore")
    deps = dependencies(src)
    return {n: o for n, o in found.items() if n.lower() not in deps and n.lower() not in OWN}


def _name_pattern(name: str) -> str:
    parts = re.split(r"[-_.\s]+", name)
    sep = r"\s+" if " " in name else r"[-_. ]?"
    return sep.join(re.escape(p) for p in parts if p)


def scan_names(copy: Path, names: dict[str, str], allowed: dict[str, str]) -> list[str]:
    """`file:riga: nome` per ogni nome estraneo trovato nella copia (parole intere, maiuscole o no)."""
    allowed_low = {a.lower() for a in allowed}
    wanted = {n: o for n, o in names.items() if n.lower() not in allowed_low}
    if not wanted:
        return []
    by_pattern = {_name_pattern(n): n for n in sorted(wanted, key=len, reverse=True)}
    regex = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(f"({p})" for p in by_pattern) + r")(?![A-Za-z0-9])", re.I)
    names_in_order = list(by_pattern.values())
    hits = []
    for rel in list_files(copy):
        if rel == INDEX:
            continue
        for number, line in enumerate(_read(copy / rel).splitlines(), 1):
            for match in regex.finditer(line):
                name = names_in_order[match.lastindex - 1] if match.lastindex else match.group(0)
                hits.append(f"{rel}:{number}: {name}")
    return hits


# ---------------------------------------------------------------- manifest

def _eval_path(node: ast.AST, env: dict[str, PurePosixPath], here: PurePosixPath) -> PurePosixPath | None:
    if isinstance(node, ast.Name):
        return here if node.id == "__file__" else env.get(node.id)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Path" and node.args:
        return _eval_path(node.args[0], env, here)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("resolve", "absolute"):
        return _eval_path(node.func.value, env, here)
    if isinstance(node, ast.Attribute) and node.attr == "parent":
        base = _eval_path(node.value, env, here)
        return base.parent if base is not None else None
    if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "parents"
            and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, int)):
        base = _eval_path(node.value.value, env, here)
        if base is not None and node.slice.value < len(base.parents):
            return base.parents[node.slice.value]
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        base = _eval_path(node.left, env, here)
        if base is not None and isinstance(node.right, ast.Constant) and isinstance(node.right.value, str):
            return base / node.right.value
        return None
    if isinstance(node, ast.BoolOp):
        for value in node.values:
            if (found := _eval_path(value, env, here)) is not None:
                return found
    return None


def _python_refs(rel: str, text: str, tracked: set[str]) -> set[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    here, env, refs = PurePosixPath(rel), {}, set()
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            if (value := _eval_path(stmt.value, env, here)) is not None:
                env[stmt.targets[0].id] = value
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and (value := _eval_path(node, env, here)) is not None:
            refs.add(value.as_posix())
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and "/" in node.value \
                and "://" not in node.value and " " not in node.value:
            refs.add(node.value.strip("/"))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            refs |= {(here.parent / f"{m}.py").as_posix() for m in mods}
    return refs


def _shell_refs(rel: str, text: str) -> set[str]:
    refs, folder = set(), PurePosixPath(rel).parent
    for raw in re.findall(r"%~dp0([^\"\r\n]+)", text) + re.findall(r"\"([^\"$`\r\n]+)\"|'([^'\r\n]+)'", text):
        for value in raw if isinstance(raw, tuple) else (raw,):
            value = value.replace("\\", "/").strip("/ ")
            if value:  # contano solo i valori che sono davvero file o cartelle del repo (unlisted_references)
                refs |= {value, (folder / value).as_posix()}
    return refs


def unlisted_references(src: Path, listed: list[str], optional: dict[str, str]) -> dict[str, str]:
    """Percorso usato dal codice ma fuori dall'elenco → file che lo usa."""
    tracked = set(list_files(src))
    dirs = {p.as_posix() for f in tracked for p in PurePosixPath(f).parents if p.as_posix() != "."}
    refs: dict[str, str] = {}
    for rel in listed:
        text = _read(src / rel)
        if rel.endswith(".py"):
            found = _python_refs(rel, text, tracked)
        elif rel.endswith((".ps1", ".bat")):
            found = _shell_refs(rel, text)
        elif rel == "frontend/package.json":
            build = json.loads(text or "{}").get("scripts", {}).get("build", "")
            found = {f"frontend/{tok}" for tok in build.split()}
        else:
            continue
        for ref in found:
            ref = PurePosixPath(*[p for p in PurePosixPath(ref).parts if p != "."]).as_posix() if ref else ""
            if ref in tracked or ref in dirs:
                refs.setdefault(ref, rel)
    listed_set = set(listed)
    missing = {}
    for ref, user in refs.items():
        if any(other.startswith(ref + "/") for other in refs):
            continue  # cartella usata come base di un percorso più lungo: conta quello
        covered = ref in listed_set or (ref in dirs and any(f.startswith(ref + "/") for f in listed_set))
        if not covered and not any(ref == o or ref.startswith(o.rstrip("/") + "/") for o in optional):
            missing[ref] = user
    return missing


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="pulizia_controlli.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("controlla")
    check.add_argument("--sorgente", type=Path, required=True)
    check.add_argument("--copia", type=Path, required=True)
    names = sub.add_parser("nomi")
    names.add_argument("--sorgente", type=Path, required=True)
    args = parser.parse_args(argv)
    found = foreign_names(args.sorgente)
    if args.cmd == "nomi":
        for name, origin in sorted(found.items(), key=lambda x: x[0].lower()):
            print(f"{name}\t{origin}")
        return 0
    manifest = load_manifest(args.sorgente / "scripts" / "versione-personale.manifest")
    listed = json.loads((args.copia / INDEX).read_text(encoding="utf-8"))["file"]
    problems = [f"Il codice usa {ref} ({user}), che non è nel manifest della copia."
                for ref, user in sorted(unlisted_references(args.sorgente, listed, manifest.optional).items())]
    hits = scan_names(args.copia, found, manifest.allowed)
    problems += [f"Nome estraneo nella copia: {hit}" for hit in hits[:30]]
    if len(hits) > 30:
        problems.append(f"... e altri {len(hits) - 30} nomi estranei.")
    for problem in problems:
        print(problem)
    print(f"Controlli della copia: {len(found)} nomi estranei cercati, {len(hits)} trovati; "
          f"{len(problems) - min(len(hits), 31)} file usati fuori dal manifest.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    raise SystemExit(main(sys.argv[1:]))
