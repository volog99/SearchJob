"""Copia personale di SearchJob (spec pulizia §2): copia i file del runtime elencati in
`scripts/versione-personale.manifest` e toglie commenti, docstring e note di provenienza senza cambiare il codice.

Python con `tokenize` (commenti) e `ast` (docstring), con il controllo che l'albero sintattico resti lo stesso;
YAML, TOML e INI con il controllo che i valori letti restino gli stessi; TypeScript con il compilatore
(`scripts/pulizia_ts.mjs`). Un file che non si elabora con sicurezza si copia intatto e si segnala.
`data/` e `.env` non si copiano mai, qualunque cosa dica il manifest.

Uso: pulizia_copia.py copia --sorgente DIR --destinazione DIR [--commit SHA] [--ref REF] [--origine DIR]
     pulizia_copia.py sostituisci --nuova DIR --destinazione DIR [--attesa SECONDI]
     pulizia_copia.py ripristina --destinazione DIR [--attesa SECONDI]
"""

from __future__ import annotations

import argparse
import ast
import configparser
import io
import json
import re
import shutil
import subprocess
import sys
import tokenize
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

INDEX = ".versione-personale.json"  # stesso nome in backend/searchjob/updates/check.py e scripts/windows/aggiorna.ps1
DEV_REPO = Path(__file__).resolve().parents[1]
KEEP_PY = ("# type:",)  # decisione 2 della spec: mypy ne ha bisogno (verificato sulla copia)
TS_SUFFIXES = (".ts", ".tsx", ".js", ".mjs")


def say(text: object) -> None:
    """Messaggio per chi lancia lo script (subito, anche quando l'uscita va in un file)."""
    sys.stdout.write(f"{text}\n")
    sys.stdout.flush()


# ---------------------------------------------------------------- manifest

def _pattern(glob: str) -> re.Pattern[str]:
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z")


@dataclass
class Manifest:
    sections: dict[str, list[tuple[str, str]]] = field(default_factory=dict)

    def _globs(self, name: str) -> list[re.Pattern[str]]:
        return [_pattern(g) for g, _ in self.sections.get(name, [])]

    def _any(self, name: str, rel: str) -> bool:
        return any(p.match(rel) for p in self._globs(name))

    def includes(self, rel: str) -> bool:
        return self._any("copia", rel) and not self._any("fuori", rel) and not protected(rel)

    def keeps_docstrings(self, rel: str) -> bool:
        return self._any("docstring", rel)

    def intact(self, rel: str) -> bool:
        return self._any("intatti", rel)

    def line_comments(self, rel: str) -> bool:
        return self._any("commenti-a-riga", rel)

    def leading_note(self, rel: str) -> bool:
        return self._any("nota-iniziale", rel)

    @property
    def skipped_tests(self) -> list[str]:
        return [test for test, _ in self.sections.get("test-esclusi", [])]

    @property
    def optional(self) -> dict[str, str]:
        return dict(self.sections.get("facoltativi", []))

    @property
    def allowed(self) -> dict[str, str]:
        return dict(self.sections.get("ammessi", []))


def load_manifest(path: Path) -> Manifest:
    m, section = Manifest(), ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = re.sub(r"(^|\s)#.*$", "", raw).strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            m.sections.setdefault(section, [])
            continue
        entry, _, reason = line.partition("  ")
        m.sections.setdefault(section, []).append((entry.strip(), reason.strip()))
    return m


class Unsafe(ValueError):
    """Il file non si elabora con sicurezza: resta intatto; il messaggio è per l'utente."""


def protected(rel: str) -> bool:
    """`data/` e `.env` della cartella principale: mai copiati, cancellati o sovrascritti (NTFS non distingue le
    maiuscole: `Data/` è la stessa cartella)."""
    # Windows toglie punti e spazi finali e salta `.`: `./Data. /x` è `data/x`
    low = "/".join(p.rstrip(". ") for p in rel.replace("\\", "/").lower().split("/") if p not in ("", "."))
    return low.split("/", 1)[0] in ("data", ".env", ".git") or low == INDEX


# ---------------------------------------------------------------- rimozione

def _remove(text: str, spans: list[tuple[int, int]], inserts: dict[int, str] | None = None) -> str:
    """Toglie gli intervalli lasciando gli a capo; una riga rimasta vuota per la rimozione sparisce."""
    inserts = inserts or {}
    gone = bytearray(len(text))
    for start, end in spans:
        for i in range(start, end):
            if text[i] != "\n":
                gone[i] = 1
    out, pos = [], 0
    for line in text.splitlines(keepends=True):
        end = pos + len(line)
        body_end = pos + len(line.rstrip("\r\n"))
        kept: list[str] = []
        touched = False
        for i in range(pos, body_end):
            if i in inserts:
                kept.append(inserts[i])
            if gone[i]:
                touched = True
            else:
                kept.append(text[i])
        body = "".join(kept)
        if touched and not body.strip():
            pos = end
            continue
        if touched and gone[body_end - 1]:
            body = body.rstrip()
        out.append(body + text[body_end:end])
        pos = end
    return "".join(out)


def _offsets(text: str) -> list[int]:
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    return starts


def _docstring_nodes(tree: ast.AST) -> list[tuple[ast.AST, ast.Expr]]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.append((node, first))
    return found


def _clean_python(text: str, keep_docstrings: bool) -> str:
    tree = ast.parse(text)
    starts, lines = _offsets(text), text.split("\n")

    def at(row: int, col_bytes: int) -> int:
        return starts[row - 1] + len(lines[row - 1].encode("utf-8")[:col_bytes].decode("utf-8"))

    spans, inserts = [], {}
    if not keep_docstrings:
        for node, doc in _docstring_nodes(tree):
            start, end = at(doc.lineno, doc.col_offset), at(doc.end_lineno or doc.lineno, doc.end_col_offset or 0)
            spans.append((start, end))
            if len(node.body) == 1 and not isinstance(node, ast.Module):
                inserts[start] = "pass"
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT and not tok.string.startswith(KEEP_PY):
            spans.append((starts[tok.start[0] - 1] + tok.start[1], starts[tok.end[0] - 1] + tok.end[1]))
    out = _remove(text, spans, inserts)
    expected = ast.parse(text)
    if not keep_docstrings:
        for node, _ in _docstring_nodes(expected):
            node.body.pop(0)  # type: ignore[attr-defined]
            if not node.body and not isinstance(node, ast.Module):  # type: ignore[attr-defined]
                node.body.append(ast.Pass())  # type: ignore[attr-defined]
    if ast.dump(ast.parse(out)) != ast.dump(expected):
        raise Unsafe("l'albero sintattico cambierebbe")
    return out


def _hash_comment_start(line: str, quotes: str) -> int | None:
    """Inizio di un commento `#` (a inizio riga o dopo uno spazio) fuori dalle virgolette, o None."""
    quote = ""
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"':
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in quotes:
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return i
        i += 1
    return None


_BLOCK = re.compile(r"(?:^|[:\-]\s*)[|>][-+0-9]*\s*$")


def _hash_spans(text: str, quotes: str, whole_lines_only: bool = False, yaml_blocks: bool = False) -> list[tuple[int, int]]:
    spans, pos, block_indent = [], 0, None
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        indent = len(body) - len(body.lstrip())
        if block_indent is not None and (not body.strip() or indent > block_indent):
            pos += len(line)
            continue
        block_indent = None
        start = _hash_comment_start(body, quotes)
        if start is not None and whole_lines_only and body[:start].strip():
            start = None
        code = body if start is None else body[:start]
        if start is not None:
            spans.append((pos + start, pos + len(body)))
        if yaml_blocks and _BLOCK.search(code.rstrip()):
            block_indent = indent
        pos += len(line)
    return spans


def _same_yaml(a: str, b: str) -> bool:
    import yaml

    return list(yaml.safe_load_all(a)) == list(yaml.safe_load_all(b))


def _ini(text: str) -> dict[str, dict[str, str]]:
    parser = configparser.RawConfigParser()
    parser.read_string(text)
    return {s: dict(parser[s]) for s in parser.sections()}


def _clean_hash(text: str, kind: str) -> str:
    if kind == "yaml":
        out = _remove(text, _hash_spans(text, "\"'", yaml_blocks=True))
        if not _same_yaml(text, out):
            raise Unsafe("i dati YAML cambierebbero")
    elif kind == "toml":
        if '"""' in text or "'''" in text:
            raise Unsafe("stringhe su più righe")
        out = _remove(text, _hash_spans(text, "\"'"))
        if tomllib.loads(out) != tomllib.loads(text):
            raise Unsafe("i valori TOML cambierebbero")
    elif kind == "ini":
        spans = [(s, e) for s, e in _hash_spans(text, "", whole_lines_only=True)]
        out = _remove(text, spans)
        if _ini(out) != _ini(text):
            raise Unsafe("i valori INI cambierebbero")
    else:  # righe intere di commento: `#` (.env.example, elenchi dichiarati nel manifest), `rem`/`::` nei .bat
        spans, pos = [], 0
        for line in text.splitlines(keepends=True):
            if (line.startswith("#") if kind == "righe" else re.match(r"\s*(rem\s|::)", line, re.I)):
                spans.append((pos, pos + len(line.rstrip("\r\n"))))
            pos += len(line)
        out = _remove(text, spans)
    return out


def _clean_css(text: str) -> str:
    spans, i, quote = [], 0, ""
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                raise Unsafe("commento non chiuso")
            spans.append((i, end + 2))
            i = end + 2
            continue
        i += 1
    return _remove(text, spans)


def _jinja_tokens(text: str) -> list[tuple[str, str]]:
    import jinja2

    out: list[tuple[str, str]] = []
    for _, kind, value in jinja2.Environment().lex(text):
        if kind.startswith("comment"):
            continue
        if kind == "data":
            value = " ".join(value.split())
            if out and out[-1][0] == "data":
                out[-1] = ("data", " ".join((out[-1][1] + " " + value).split()))
                continue
        out.append((kind, value))
    return [t for t in out if t != ("data", "")]


def _clean_jinja(text: str) -> str:
    out = _remove(text, [(m.start(), m.end()) for m in re.finditer(r"\{#.*?#\}", text, re.S)])
    if _jinja_tokens(out) != _jinja_tokens(text):
        raise Unsafe("il modello cambierebbe")
    return out


def _clean_ps1(text: str) -> str:
    spans, pos, here, block = [], 0, "", False
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        stripped = body.strip()
        if here:
            if body.startswith(here):
                here = ""
        elif block or stripped.startswith("<#"):
            block = "#>" not in stripped
            spans.append((pos, pos + len(body)))
        elif stripped.startswith("#") and not stripped.lower().startswith("#requires"):
            spans.append((pos, pos + len(body)))
        elif stripped.endswith(('@"', "@'")):
            here = stripped[-1] + "@"
        pos += len(line)
    return _remove(text, spans)


def _clean_leading_note(text: str) -> str:
    """Solo il commento HTML in cima al file (nota per chi sviluppa): il resto è il testo del prompt e non si tocca."""
    match = re.match(r"<!--.*?-->[ \t]*\r?\n?", text, re.S)
    if match is None:
        raise Unsafe("nessuna nota in cima al file (il manifest va aggiornato)")
    return text[match.end():]


def clean_text(rel: str, text: str, keep_docstrings: bool = False, line_comments: bool = False,
               leading_note: bool = False) -> tuple[str, str | None]:
    """(testo pulito, nota): con una nota il file resta intatto e lo script lo segnala."""
    bom = "﻿" if text.startswith("﻿") else ""
    body, name = text[len(bom):], rel.rsplit("/", 1)[-1]
    try:
        if leading_note:
            out = _clean_leading_note(body)
        elif name.endswith(".py"):
            out = _clean_python(body, keep_docstrings)
        elif name.endswith((".yaml", ".yml")):
            out = _clean_hash(body, "yaml")
        elif name.endswith(".toml"):
            out = _clean_hash(body, "toml")
        elif name.endswith(".ini"):
            out = _clean_hash(body, "ini")
        elif name == ".env.example" or line_comments:
            out = _clean_hash(body, "righe")
        elif name.endswith(".bat"):
            out = _clean_hash(body, "bat")
        elif name.endswith(".css"):
            out = _clean_css(body)
        elif name.endswith(".j2"):
            out = _clean_jinja(body)
        elif name.endswith(".ps1"):
            out = _clean_ps1(body)
        else:
            return text, None
    except Unsafe as exc:  # i nostri motivi, già scritti per l'utente
        return text, f"copiato intatto: {exc}"
    except (SyntaxError, tokenize.TokenError):
        return text, "copiato intatto: il codice Python non si legge"
    except (tomllib.TOMLDecodeError, configparser.Error):
        return text, "copiato intatto: la configurazione non si legge"
    except Exception:  # noqa: BLE001 - un formato inatteso non ferma la copia: il file resta intatto
        return text, "copiato intatto: formato non riconosciuto"
    return bom + out, None


# ---------------------------------------------------------------- copia

@dataclass
class Report:
    files: list[str]
    intact: list[tuple[str, str]]


def list_files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def _clean_typescript(dst: Path, rels: list[str]) -> list[tuple[str, str]]:
    if not rels:
        return []
    bun = shutil.which("bun")
    frontend = DEV_REPO / "frontend"
    if bun is None or not (frontend / "node_modules" / "typescript").is_dir():
        return [(rel, "copiato intatto: servono bun e `bun install` in frontend") for rel in rels]
    listing = dst.parent / f"{dst.name}.ts-elenco.txt"
    listing.write_text("\n".join(str(dst / rel) for rel in rels), encoding="utf-8", newline="\n")
    try:
        out = subprocess.run([bun, str(DEV_REPO / "scripts" / "pulizia_ts.mjs"), str(frontend), f"@{listing}"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, check=False)
    finally:
        listing.unlink(missing_ok=True)
    if out.returncode != 0:
        return [(rel, "copiato intatto: la pulizia di TypeScript non è riuscita") for rel in rels]
    root = str(dst)
    return [(Path(f).relative_to(root).as_posix(), note) for f, note in json.loads(out.stdout or "[]")]


def make_copy(src: Path, dst: Path, manifest: Manifest, commit: str, ref: str, origin: Path) -> Report:
    files = [rel for rel in list_files(src) if manifest.includes(rel)]
    intact: list[tuple[str, str]] = []
    typescript: list[str] = []
    for rel in files:
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (src / rel).read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            target.write_bytes(data)
            continue
        if manifest.intact(rel):
            target.write_bytes(data)
            continue
        if rel.endswith(TS_SUFFIXES) or re.search(r"(^|/)tsconfig[^/]*\.json$", rel):
            target.write_bytes(data)
            typescript.append(rel)
            continue
        out, note = clean_text(rel, text, manifest.keeps_docstrings(rel), manifest.line_comments(rel),
                               manifest.leading_note(rel))
        if note:
            intact.append((rel, note))
        target.write_bytes(out.encode("utf-8"))
    intact += _clean_typescript(dst, typescript)
    index = {"commit": commit, "ref": ref, "sorgente": origin.as_posix(), "creata": datetime.now(UTC).isoformat(),
             "file": files, "intatti": [rel for rel, _ in intact]}
    (dst / INDEX).write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    return Report(files, intact)


def main(argv: list[str]) -> int:
    from pulizia_sostituzione import add_commands

    parser = argparse.ArgumentParser(prog="pulizia_copia.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    copy = sub.add_parser("copia")
    copy.add_argument("--sorgente", type=Path, required=True)
    copy.add_argument("--destinazione", type=Path, required=True)
    copy.add_argument("--commit", default="")
    copy.add_argument("--ref", default="main")
    copy.add_argument("--origine", type=Path, default=DEV_REPO)
    add_commands(sub)
    args = parser.parse_args(argv)
    if args.cmd != "copia":
        return int(args.run(args))
    manifest = load_manifest(args.sorgente / "scripts" / "versione-personale.manifest")
    report = make_copy(args.sorgente, args.destinazione, manifest, args.commit, args.ref, args.origine)
    say(f"Copia preparata: {len(report.files)} file.")
    for rel, note in report.intact:
        say(f"Attenzione: {rel}: {note}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    raise SystemExit(main(sys.argv[1:]))
