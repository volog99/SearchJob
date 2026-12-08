# ruff: noqa: T201  (script a riga di comando)
"""Parte generata di `MAPPA.md`:elenco dei file del runtime con le righe, import tra i moduli, percorsi pubblici
dell'API, ruoli e pagine. Le descrizioni a mano restano fuori dal blocco generato.

Uso (dalla radice del repo):
  py -3 -I scripts/genera_mappa.py            stampa il blocco generato
  py -3 -I scripts/genera_mappa.py --scrivi   lo riscrive in MAPPA.md tra i due marcatori
Solo libreria standard. Il controllo `scripts/controlla_mappa.py` non pretende il blocco aggiornato (le righe
cambiano a ogni PR): si rigenera quando serve.
"""

import ast
import functools
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

INIZIO = "<!-- GENERATO:INIZIO (scripts/genera_mappa.py, non modificare a mano) -->"
FINE = "<!-- GENERATO:FINE -->"

# Il runtime è ciò che serve a far partire e far girare l'app (spec pulizia §2): il resto è sviluppo.
RUNTIME_PREFIXES = (
    "backend/searchjob/",
    "roles/",
    "catalog/",
    "data-static/",
    "frontend/src/",
    "frontend/public/",
    "scripts/windows/",
)
RUNTIME_FILES = frozenset(
    {
        "backend/pyproject.toml",
        "backend/uv.lock",
        "backend/alembic.ini",
        "frontend/package.json",
        "frontend/bun.lock",
        "frontend/bunfig.toml",
        "frontend/components.json",
        "frontend/index.html",
        "frontend/openapi-ts.config.ts",
        "frontend/tsconfig.json",
        "frontend/tsconfig.build.json",
        "frontend/tsconfig.node.json",
        "frontend/vite.config.ts",
        "frontend/scripts/routes.mjs",
        "scripts/setup_env.py",
        "scripts/avvio_passi.py",
        "Avvia SearchJob.bat",
        "Ferma SearchJob.bat",
    }
)
# Cartelle dentro il runtime che non sono sorgenti: il build del frontend copiato nel backend
EXCLUDED_PREFIXES = ("backend/searchjob/frontend/",)


def runtime_files(tracked: list[str]) -> list[str]:
    """I file tracciati che fanno parte del runtime, in ordine."""
    out = [
        p
        for p in tracked
        if (p in RUNTIME_FILES or p.startswith(RUNTIME_PREFIXES)) and not p.startswith(EXCLUDED_PREFIXES)
    ]
    return sorted(out)


@functools.cache  # il controllo confronta ogni voce con ogni file: senza cache 25 s, con cache meno di 1 s
def _regex(pattern: str) -> re.Pattern[str]:
    parts = re.split(r"(\*\*|\*)", pattern)
    body = "".join(".*" if p == "**" else "[^/]*" if p == "*" else re.escape(p) for p in parts)
    return re.compile(body + r"\Z")


def matches(pattern: str, path: str) -> bool:
    """`*` copre dentro una cartella, `**` anche le sottocartelle."""
    return _regex(pattern).match(path) is not None


def parse_entries(text: str) -> list[tuple[str, str]]:
    """Le voci a mano: righe «- `percorso o modello` — descrizione», che può continuare sulle righe rientrate."""
    entries: list[tuple[str, str]] = []
    a, b = text.find(INIZIO), text.find(FINE)
    if 0 <= a < b:  # il blocco generato non è una voce a mano
        text = text[:a] + text[b + len(FINE) :]
    for line in text.splitlines():
        m = re.match(r"^- `([^`]+)` — ?(.*)$", line)
        if m:
            entries.append((m.group(1), m.group(2).strip()))
        elif entries and line.startswith("  ") and line.strip():
            path, desc = entries[-1]
            entries[-1] = (path, (desc + " " + line.strip()).strip())
    return entries


def _lines(root: Path, rel: str) -> int:
    try:
        return (root / rel).read_bytes().count(b"\n")
    except OSError:
        return 0


def _module_of(rel: str) -> str | None:
    parts = rel.split("/")
    if rel.startswith("backend/searchjob/") and len(parts) > 3 and rel.endswith(".py"):
        return parts[2]
    return None


def _imports(root: Path, rel: str) -> set[str]:
    try:
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            parts = node.module.split(".")
            if parts[0] == "searchjob" and len(parts) > 1:
                found.add(parts[1])
            elif node.module == "searchjob":
                found.update(a.name for a in node.names)
        elif isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split(".")
                if parts[0] == "searchjob" and len(parts) > 1:
                    found.add(parts[1])
    return found


def _routes(root: Path, rel: str) -> list[str]:
    try:
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    prefix = ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "APIRouter":
            for kw in node.keywords:
                if kw.arg == "prefix" and isinstance(kw.value, ast.Constant):
                    prefix = str(kw.value.value)
    out: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for dec in node.decorator_list:
            if (
                isinstance(dec, ast.Call)
                and isinstance(dec.func, ast.Attribute)
                and dec.func.attr in {"get", "post", "put", "patch", "delete"}
                and dec.args
                and isinstance(dec.args[0], ast.Constant)
            ):
                out.append(f"{dec.func.attr.upper()} {prefix}{dec.args[0].value}")
    return out


def _page_url(rel: str) -> str | None:
    name = rel.removeprefix("frontend/src/routes/")
    if name.startswith("__") or name == "_layout.tsx" or not name.endswith(".tsx"):
        return None
    name = name.removeprefix("_layout/").removesuffix(".tsx")
    segs = [s.rstrip("_") for s in name.replace(".", "/").split("/")]
    if segs and segs[-1] == "index":
        segs = segs[:-1]
    return "/" + "/".join(segs)


def genera(root: Path, tracked: list[str]) -> str:
    files = runtime_files(tracked)
    by_dir: dict[str, list[str]] = defaultdict(list)
    for f in files:
        by_dir[f.rsplit("/", 1)[0] if "/" in f else "."].append(f)

    out: list[str] = ["### File del runtime (nome e righe)", ""]
    total = 0
    for d in sorted(by_dir):
        items = sorted(by_dir[d])
        n = sum(_lines(root, f) for f in items)
        total += n
        names = ", ".join(f"{f.rsplit('/', 1)[-1]} ({_lines(root, f)})" for f in items)
        out.append(f"- `{d}/` — {len(items)} file, {n} righe: {names}")
    out += ["", f"Totale: {len(files)} file, {total} righe.", "", "### Import tra i moduli del backend", ""]

    graph: dict[str, set[str]] = defaultdict(set)
    modules = {m for f in files if (m := _module_of(f))}
    for f in files:
        mod = _module_of(f)
        if mod:
            graph[mod] |= {i for i in _imports(root, f) if i in modules and i != mod}
    for mod in sorted(graph):
        if graph[mod]:
            out.append(f"- {mod} → {', '.join(sorted(graph[mod]))}")

    out += ["", "### Percorsi pubblici dell'API", ""]
    for f in files:
        if f.startswith("backend/searchjob/") and "/routes/" in f and f.endswith(".py"):
            routes = _routes(root, f)
            if routes:
                out.append(f"- `{f.rsplit('/', 1)[-1]}`: " + ", ".join(routes))

    out += ["", "### Ruoli AI", ""]
    roles = sorted({f.split("/")[1] for f in files if f.startswith("roles/") and f.count("/") >= 2})
    for r in roles:
        if r.startswith("_"):
            continue
        prompts = sum(1 for f in files if f.startswith(f"roles/{r}/") and f.endswith(".md"))
        skills = sum(1 for f in files if f.startswith(f"roles/{r}/skills/"))
        out.append(f"- {r}: {prompts} prompt ({skills} skill)")

    out += ["", "### Pagine dell'interfaccia", ""]
    pages = sorted(u for f in files if f.startswith("frontend/src/routes/") and (u := _page_url(f)))
    out.append(", ".join(f"`{p}`" for p in pages))
    return "\n".join(out) + "\n"


def scrivi(mappa: Path, root: Path, tracked: list[str]) -> None:
    """Riscrive il blocco tra i due marcatori; il resto del file non si tocca."""
    text = mappa.read_text(encoding="utf-8")
    a, b = text.find(INIZIO), text.find(FINE)
    if a < 0 or b < a:
        raise SystemExit("MAPPA.md: mancano i marcatori del blocco generato")
    new = text[: a + len(INIZIO)] + "\n" + genera(root, tracked) + text[b:]
    mappa.write_text(new, encoding="utf-8", newline="\n")


def git_tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True, encoding="utf-8")
    return [line for line in out.stdout.split("\n") if line]


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[1]
    tracked = git_tracked(root)
    if "--scrivi" in argv:
        scrivi(root / "MAPPA.md", root, tracked)
        print("MAPPA.md: blocco generato aggiornato")
    else:
        print(genera(root, tracked))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
