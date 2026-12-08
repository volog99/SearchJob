"""Contratti dal registro degli errori (`docs/ottimizzazione/errori.md`) sui file del repository, non sul codice
Python: il numero nel nome del test è quello della regola nel registro.

- 70: gli script `.sh` hanno fine riga LF (`.gitattributes`), se no bash si rompe;
- 105: i comandi `npx` e `uvx` dei cataloghi hanno la versione fissata;
- 102: niente chiavi API nel codice, nemmeno quelle «pubbliche» di un'app (si leggono dalla cassaforte).
"""

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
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


# E3, fine riga (errori 85, 128, 161, 184, 289, 294): con `eol=lf` in .gitattributes Git su Windows non estrae CRLF,
# quindi lint e generatori non «modificano» centinaia di file e il diff non stampa avvisi.
def test_85_161_289_text_files_are_checked_out_with_lf() -> None:
    attributes = (REPO / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "* text=auto eol=lf" in attributes
    assert "frontend/src/routeTree.gen.ts text eol=lf" in attributes
    lines = _tracked("--eol")
    assert len(lines) > 500
    assert [x for x in lines if x.split()[0] in ("i/crlf", "i/mixed") and "eol=crlf" not in x] == []
    # errore 294: dopo un cambio di attributi la copia di lavoro resta CRLF (scripts/fine-riga.py)
    assert [x for x in lines if x.split()[1] == "w/crlf" and "eol=lf" in x] == []


# E3, YAML e configurazione.
def _text(name: str) -> str:
    return (REPO / name).read_text(encoding="utf-8")


def test_86_350_every_yaml_of_the_project_parses() -> None:
    files = _tracked("catalog/*.yaml", "roles/*.yaml", ".github/workflows/*.yml")
    assert len(files) > 25
    for name in files:
        yaml.safe_load(_text(name))
    with pytest.raises(yaml.YAMLError):  # il «: » non tra virgolette dei due errori
        yaml.safe_load("run: grep -o 'a': b")


def test_303_generated_folders_are_excluded_from_biome_and_no_npx() -> None:
    ignored = [x.strip("/") for x in _text("frontend/.gitignore").splitlines()
               if x.startswith("/") or x in ("dist", "dist-ssr")]
    includes = json.loads(_text("frontend/biome.json"))["files"]["includes"]
    assert len(ignored) >= 5
    assert [d for d in ignored if not any(i.removeprefix("!**/").startswith(d) for i in includes)] == []
    commands = [x for f in _tracked("scripts/*.sh") for x in _code_lines(_text(f))]
    commands += list(json.loads(_text("frontend/package.json"))["scripts"].values())
    assert [x for x in commands if re.search(r"(^|[\s;&|(])npx\s", x)] == []


def _code_lines(script: str) -> list[str]:
    return [x for x in script.splitlines() if not x.lstrip().startswith("#")]


def test_314_ci_jobs_that_run_the_backend_tests_install_its_browser() -> None:
    jobs = yaml.safe_load(_text(".github/workflows/check.yml"))["jobs"]
    runs = {name: " ".join(str(s.get("run", "")) for s in job["steps"]) for name, job in jobs.items()}
    # «documenti» esegue solo i test che leggono i documenti: nessuno apre un browser
    testing = [name for name, text in runs.items()
               if name != "documenti" and re.search(r"pytest|check\.sh|e2e\.sh", text)]
    assert len(testing) >= 2
    assert [n for n in testing if "uv run playwright install" not in runs[n]] == []


def test_71_ci_runs_the_tests_on_windows_and_linux() -> None:
    # Linux subito (codice, test, e2e); Windows dopo Linux (codice-win, test-win, e2e-win), mai in bozza
    jobs = yaml.safe_load(_text(".github/workflows/check.yml"))["jobs"]
    for name in ("codice", "test", "e2e"):
        assert jobs[name]["strategy"]["matrix"]["os"] == ["ubuntu-latest"]
    for name in ("codice-win", "test-win", "e2e-win"):
        assert jobs[name]["strategy"]["matrix"]["os"] == ["windows-latest"]
        assert "needs.giri.outputs.windows != 'no'" in jobs[name]["if"]
    step = next(s for s in jobs["giri"]["steps"] if s.get("id") == "giri")["run"]
    assert "windows=no" in step and "windows=si" in step
    assert step.index('BOZZA" = true') < step.index("controlli_pr.py giri")  # Windows non parte in bozza


def test_423_424_282_e2e_options_are_set_in_one_place() -> None:
    config = _text("frontend/playwright.config.ts")
    trace = re.search(r"\btrace: *(.+),\s*$", config, re.M)
    assert trace, "opzione trace assente"
    # spenta in locale e su Windows (errore 424); tenuta solo in CI fuori da Windows
    assert re.fullmatch(r"['\"]off['\"]", trace.group(1)) or trace.group(1) == (
        "process.env.CI && process.env.RUNNER_OS !== 'Windows' ? 'retain-on-failure' : 'off'"
    ), "la traccia resta spenta in locale e su Windows (errore 424)"
    fixed = [f"{f}: {x}" for f in _tracked("scripts/*.sh") for x in _code_lines(_text(f))
             if re.search(r"--(trace|retries|workers)\b", x) and "echo " not in x]
    assert fixed == [], "un'opzione di Playwright scritta in uno script vince sulla configurazione (errore 423)"
    assert re.search(r"^export VITE_API_URL=", _text("scripts/e2e.sh"), re.M), "errore 282"


def test_557_ollama_models_in_the_catalog_have_a_tag() -> None:
    models = list(re.findall(r"\{id: \"([^\"]+)\", provider: ollama", _text("catalog/models.yaml")))
    assert len(models) >= 3
    assert [m for m in models if ":" not in m] == []


def test_115_ruff_refuses_date_today_in_tests() -> None:
    out = subprocess.run([sys.executable, "-m", "ruff", "check", "--no-fix", "--stdin-filename", "tests/finto.py", "-"],
                         input="from datetime import date\n\nTODAY = date.today()\n", capture_output=True,
                         text=True, encoding="utf-8", cwd=REPO / "backend")
    assert out.returncode == 1 and "DTZ011" in out.stdout


def _control_chars(data: bytes) -> bool:
    return any(c in data for c in (1, 7, 8, 11))


def test_no_control_characters_in_the_sources() -> None:
    """Errore 692: uno script di sostituzione ha scritto un backspace al posto di una sequenza di una regex."""
    files = _tracked("backend/searchjob/*.py", "backend/tests/*.py", "frontend/src/*.ts*", "frontend/tests/*.ts*",
                     "scripts/*", ".claude/hooks/*.py")
    assert len(files) > 500
    assert [f for f in files if _control_chars((REPO / f).read_bytes())] == []
    assert _control_chars(bytes([114, 92, 8]))
