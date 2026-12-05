"""Contratti dal registro degli errori (`docs/ottimizzazione/errori.md`) sui file del repository, non sul codice
Python: il numero nel nome del test è quello della regola nel registro.

- 70: gli script `.sh` hanno fine riga LF (`.gitattributes`), se no bash si rompe;
- 105: i comandi `npx` e `uvx` dei cataloghi hanno la versione fissata;
- 102: niente chiavi API nel codice, nemmeno quelle «pubbliche» di un'app (si leggono dalla cassaforte).
"""

import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).parents[2]


def _tracked(*paths: str) -> list[str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", *paths], capture_output=True, text=True,
                         encoding="utf-8", check=True)
    return out.stdout.splitlines()


def test_70_shell_scripts_have_lf_line_endings() -> None:
    attributes = (REPO / ".gitattributes").read_text(encoding="utf-8").splitlines()
    scripts = _tracked("*.sh")
    crlf = [s for s in scripts if b"\r\n" in (REPO / s).read_bytes()]
    assert "*.sh text eol=lf" in attributes
    assert len(scripts) >= 10, "il controllo non trova più gli script"
    assert crlf == [], f"script .sh con fine riga CRLF (regola 70): {crlf}"


def _commands(node: Any) -> list[list[str]]:
    if isinstance(node, dict):
        return [c for v in node.values() for c in _commands(v)]
    if isinstance(node, list):
        if node and node[0] in ("npx", "uvx"):
            return [[str(x) for x in node]]
        return [c for v in node for c in _commands(v)]
    return []


def _package(command: list[str]) -> str:
    args = command[1:]
    if "--from" in args:
        return args[args.index("--from") + 1]
    return next((a for a in args if not a.startswith("-")), "")


def pinned(command: list[str]) -> bool:
    """`npx -y @scope/pacchetto@1.2.3` e `uvx pacchetto==1.2.3` (o `@1.2.3`) sì; senza versione no."""
    package = _package(command)
    name, _, version = package.removeprefix("@").partition("==" if "==" in package else "@")
    return bool(name) and version[:1].isdigit()


def test_105_pinned_recognises_versions() -> None:
    assert pinned(["npx", "-y", "@modelcontextprotocol/server-memory@2.1.0"])
    assert pinned(["uvx", "mcp-server-fetch==2026.11.4"])
    assert pinned(["uvx", "--from", "pacchetto@1.0", "comando"])
    assert not pinned(["npx", "-y", "@modelcontextprotocol/server-memory"])
    assert not pinned(["npx", "-y", "@modelcontextprotocol/server-memory@latest"])
    assert not pinned(["uvx", "mcp-server-fetch"])


def test_105_catalog_npx_and_uvx_commands_are_pinned() -> None:
    commands = [c for f in sorted((REPO / "catalog").glob("*.yaml"))
                for c in _commands(yaml.safe_load(f.read_text(encoding="utf-8")))]
    assert len(commands) >= 3, "il controllo non trova più i comandi npx/uvx dei cataloghi"
    assert [c for c in commands if not pinned(c)] == [], "comando npx/uvx senza versione fissata (regola 105)"


# Formati noti di chiavi e assegnazioni di una stringa lunga a un nome da segreto.
KEY_FORMATS = re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35}|gh[pousr]_[A-Za-z0-9]{36}"
                         r"|xox[abpr]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|glpat-[A-Za-z0-9_-]{20}|hf_[A-Za-z0-9]{30,}")
KEY_ASSIGNED = re.compile(r"(?i)\b\w*(?:api_?key|app_?key|app_?id|secret|token|password)\w*[\"']?\s*[:=]\s*"
                          r"[\"']([A-Za-z0-9_\-+/=]{16,})[\"']")
FAKE_WORDS = ("prova", "esempio", "example", "finta", "fake", "changethis")
SUFFIXES = (".py", ".ts", ".tsx", ".yaml", ".yml", ".json", ".sh", ".ps1", ".toml")


def secrets_in(text: str) -> list[str]:
    found = KEY_FORMATS.findall(text)
    found += [v for v in KEY_ASSIGNED.findall(text) if not any(w in v.lower() for w in FAKE_WORDS)]
    return found


def test_102_secrets_in_recognises_keys() -> None:
    assert secrets_in('APP_KEY = "a1B2c3D4e5F6g7H8i9J0"')
    assert secrets_in("token: sk-ant-abcdefghijklmnopqrstuvwxyz")
    assert secrets_in('headers = {"x-api-key": "AIza' + "0" * 35 + '"}')
    assert not secrets_in('SECRET_KEY="chiave-di-prova-per-gli-e2e-0123456789abcdef"')
    assert not secrets_in('api_key = keys.get_key("jooble")')


def test_102_no_api_keys_in_code() -> None:
    files = [f for f in _tracked("backend/searchjob", "frontend/src", "catalog", "roles", "scripts")
             if f.endswith(SUFFIXES)]
    found = {f: s for f in files if (s := secrets_in((REPO / f).read_text(encoding="utf-8", errors="replace")))}
    assert len(files) >= 500, "il controllo non trova più i file del codice"
    assert found == {}, f"chiavi API scritte nel codice (regola 102): si leggono dalla cassaforte. {list(found)}"
