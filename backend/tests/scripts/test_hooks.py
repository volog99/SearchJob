"""Hook di `.claude/hooks/`: ogni blocco ha il comando dell'errore originale (numero del registro) e i comandi
legittimi che gli somigliano devono passare."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HOOKS = ROOT / ".claude" / "hooks"


def _load(name: str):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load("bash_guard")
stop = _load("stop_guard")

BLOCKED = {
    "1100": "timeout 600 py -3 -I scripts/mutazioni.py",
    "1100-uv": "cd backend && timeout -k 5 -s KILL 10m uv run python ../scripts/mutazioni.py 2>&1 | tail -3",
    "1100-virgolette": "PYTHONUTF8=1 timeout --signal=INT 600 py -3 \"scripts/mutazioni.py\"",
    "M1-diretto": "gh pr merge 12 --squash",
    "M1-spazi": "gh  pr  merge 12 --squash",
    "M1-and": "scripts/attendi-ci.sh 12 && gh pr merge 12 --squash --match-head-commit abc",
    "M1-punto-e-virgola": "git status; gh pr merge 12",
    "M1-repo": "gh -R volog99/SearchJob pr merge 12",
    "M1-api": "gh api -X PUT repos/volog99/SearchJob/pulls/12/merge",
    "M1-api-method": "gh api --method PUT repos/volog99/SearchJob/pulls/12/merge -f merge_method=squash",
    "370-barra": "sed -i 's|a|b\\\\c|g' a.py",
    "30-python-m": "uv run python -m pytest -q | tail -1 && git commit -m x",
    "30-bun": "cd frontend && bun run test:unit | tail -3; git push",
    "30-dopo-here-string": "grep -c a <<< \"$x\"\npytest -q | tail -1; git commit -m x",
    "30-dopo-aritmetica": "echo $((1<<n))\npytest -q | tail -1; git commit -m x",
    "30-dopo-citazione": "echo 'a <<EOF'\npytest -q | tail -1; git commit -m x",
    "78": "uv run ruff format searchjob/core/db.py",
    "692-script-poi-eseguito": "cat > /tmp/edit.py <<'EOF'\ns = '\\n'\nEOF\npy -3 -I /tmp/edit.py",
    "701": "cat > /dev/null; echo ok",
    "if-else": "if uv run pytest -q; then echo ok; else git push; fi",
    "if-dopo": "if uv run pytest -q; then echo ok; fi; git push",
    "if-negato": "if ! uv run pytest -q; then git push; fi",
    "30": "uv run pytest tests/x.py -q | tail -1; scripts/commit.sh 'x'",
    "256": "bun run lint >/dev/null 2>&1; scripts/commit.sh 'x'",
    "256-a-capo": "bun run lint\ngit commit -m x",
    "257": "scripts/quick.sh 2>&1 | tail -3 && scripts/commit.sh 'x'",
    "626": "ruff check a.py | tail -2 && git commit -m x",
    "626-mutate": "scripts/mutate.sh a b c -- bash -c 'uv run pytest t.py | tail -3'",
    "90": "python3 - <<'EOF'\nfrom pathlib import Path\np = Path('a.tsx')\np.write_bytes(b'x\\n')\nEOF",
    "330": "cat > /dev/null; py -3 -I - <<EOF\nopen('t.py', 'w', newline='').write('a\\n')\nEOF",
    "624": "py -3 -I -c \"import re; open('a.py','wb').write(rb'(?<!\\\\)')\"",
    "370": "sed -i 's/x/\"\\n\"/' a.py",
    "230": "sed -i '31s/a/b/' a.tsx",
    "230-intervallo": "sed -i -e '3,5d' a.tsx",
    "470": "python3 - <<'EOF'\nfrom pathlib import Path\np = Path('a.py')\np.write_text(p.read_text(encoding='utf-8'), encoding='utf-8')\nEOF",
    "640": "py -3 -I - <<'EOF'\ns = open('a', encoding='utf-8').read()\nopen('a', 'w', encoding='utf-8').write(s)\nEOF",
    "228": "grep -n useQuery frontend/src/client/sdk.gen.ts",
    "295": "cd frontend && grep -n foo src/client/types.gen.ts | head -5",
    "617": "grep -rn foo openapi.json",
    "192": "scripts/start.sh | tail -5",
    "192-avvio": "bash scripts/avvio.sh 2>&1 | tail",
    "372": "gh pr checks 12 --watch",
    "399": "gh pr create --body-file pr-e2.md && timeout 600 gh pr checks 12 --watch",
    "577": "gh pr create --title x --body-file pr.md",
    "655": "python - a || py -3 - <<EOF\nprint(1)\nEOF",
    "collaudo-giunzione": "cd .claude/worktrees/c0a && powershell -Command \"New-Item -ItemType Junction "
                          "-Path frontend/node_modules -Target C:/repo/frontend/node_modules\"",
    "collaudo-symlink": "cd .claude/worktrees/c0a && pwsh -c 'New-Item -ItemType SymbolicLink -Path a -Target ../..'",
    "collaudo-mklink-j": "cmd //c mklink /J .claude\\worktrees\\c0a\\frontend\\node_modules C:\\repo\\node_modules",
    "collaudo-mklink-d": "cd .claude/worktrees/c0a; cmd /c mklink /D backend\\.venv ..\\..\\..\\backend\\.venv",
    "collaudo-ln": "ln -s ../../../frontend/node_modules .claude/worktrees/c0a/frontend/node_modules",
    "collaudo-ln-sf": "cd .claude/worktrees/c0a && ln -sf ../../../backend/.venv backend/.venv",
    "collaudo-mklink-git-bash": "cmd //c mklink //J .claude/worktrees/c0a/frontend/node_modules C:/repo/node_modules",
    "collaudo-mklink-git-bash-d": "cd .claude/worktrees/c0a && cmd //c mklink //D a C:/repo/backend/.venv",
    "collaudo-ni": "cd .claude/worktrees/c0a && powershell -c \"ni -ItemType Junction -Path a -Target C:/repo\"",
    "collaudo-ln-f-s": "cd .claude/worktrees/c0a && ln -f -s ../../../frontend/node_modules frontend/node_modules",
    "collaudo-ln-n-s": "cd .claude/worktrees/c0a && ln -n -s ../../../frontend/node_modules frontend/node_modules",
    "collaudo-ln-sfn": "cd .claude/worktrees/c0a && ln -sfn ../../../frontend/node_modules frontend/node_modules",
}

ALLOWED = [
    "timeout 600 uv run pytest tests/scripts/test_mutazioni.py -q",
    "timeout 60 uv run ruff check ../scripts/mutazioni.py",
    "timeout 10 grep -n GUARDS scripts/mutazioni.py",
    "timeout 5 git status; py -3 -I scripts/mutazioni.py",
    "bash scripts/unisci-tappa.sh 123",
    "scripts/unisci-tappa.sh 123 && git pull --ff-only",
    "gh pr view 12",
    "gh pr view 12 --json mergeable",
    "git merge origin/main",
    "gh api repos/volog99/SearchJob/pulls/12/merge",
    "echo 'gh pr merge 12'",
    "cat > /tmp/gen.py <<'EOF'\nprint(1)\nEOF\npy -3 -I /tmp/gen.py",
    "ls | cat > /dev/null",
    "cat > /dev/null < a.txt",
    "sed -i 's/\\r$//' a.py",
    "sed -i -e 's/\\t/  /g' a.py",
    "cat scripts/check.sh | head && git commit -m x",
    "grep -rn pytest docs | head; git push",
    "uv run ruff format --check a.py",
    "git commit -m 'mai ruff format'",
    "bunx biome format --write a.ts; git commit -m x",
    "grep -n 'sed -i' <<< \"$x\"",
    "uv run pytest tests/x.py -q | tail -5",
    "if uv run pytest -q; then git push; fi",
    "if uv run ruff check a.py; then scripts/commit.sh x; else echo no; fi",
    "while ! uv run pytest -q; do echo rosso; done",
    "set -o pipefail; scripts/quick.sh | tail -3 && scripts/commit.sh 'x'",
    "uv run ruff check a.py && scripts/commit.sh 'x'",
    "uv run pytest -q && git commit -m 'x' && git push",
    "git log --oneline | head -3 && git commit -m x",
    "scripts/commit.sh 'prima: pytest | tail; poi commit'",
    "git commit -m \"$(cat <<'EOF'\npytest | tail -1; git commit\ngh pr checks 1 --watch\nEOF\n)\"",
    "uv run ruff check a.py; echo $?",
    "cat > a.py <<'EOF'\nx = '\\n'\nEOF",
    "py -3 -I - <<'EOF'\nimport re\nprint(re.findall(r'\\d+', open('a', encoding='utf-8').read()))\nEOF",
    "py -3 -I - <<'EOF'\nopen('nuovo.txt', 'w', encoding='utf-8').write('ciao')\nEOF",
    "py -3 -I - <<'EOF'\nfrom pathlib import Path\np = Path('a')\np.write_bytes(p.read_bytes())\nEOF",
    "py -3 -I -c \"print('a\\n')\"",  # prepr: ok, codice finto del test
    "sed -i 's/foo\\.bar/x/' a.py",
    "sed -n '31,40p' a.tsx",
    "sed 's/a/\\n/' a.txt",
    "grep -o 'useQuery[A-Za-z]*' frontend/src/client/sdk.gen.ts",
    "grep -n foo frontend/src/client/sdk.gen.ts | cut -c1-200",
    "grep -c foo openapi.json",
    "grep -rn foo frontend/src --exclude='*.gen.ts'",
    "scripts/avvio.sh > /tmp/avvio.log 2>&1",
    "cat scripts/avvio.sh | head -20",
    "timeout 900 scripts/attendi-ci.sh 12",
    "gh pr checks 12",
    "gh pr create --body-file pr-e2.md",
    "echo 'gh pr checks 12 --watch'",
    "grep -rn 'sed -i' docs | head",
    "ln -s /tmp/a /tmp/b",  # fuori dai worktree
    "cd .claude/worktrees/c0a && powershell -Command \"New-Item -ItemType Directory -Path a\"",
    "grep -rn 'mklink /J' .claude/worktrees/c0a/docs",
    "cd .claude/worktrees/c0a && git commit -m 'niente ln -s né mklink /J'",
    "cd .claude/worktrees/c0a && ls -s && git ln",
    "cd .claude/worktrees/c0a && ln -f a b",  # collegamento fisso a un file, non simbolico
]


@pytest.mark.parametrize("command", BLOCKED.values(), ids=BLOCKED.keys())
def test_bash_guard_blocks_the_original_mistake(command: str) -> None:
    assert guard.problems(command), command


@pytest.mark.parametrize("command", ALLOWED)
def test_bash_guard_lets_legitimate_commands_pass(command: str) -> None:
    assert guard.problems(command) == [], command


def _hook(name: str, payload: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-I", str(HOOKS / f"{name}.py")], input=json.dumps(payload),
                          capture_output=True, text=True, encoding="utf-8", timeout=30)


def test_bash_guard_merge_message_names_the_script() -> None:
    assert "scripts/unisci-tappa.sh <n>" in guard.problems(BLOCKED["M1-diretto"])[0]


def test_bash_guard_exit_codes() -> None:
    bad = _hook("bash_guard", {"tool_name": "Bash", "tool_input": {"command": BLOCKED["577"]}})
    assert bad.returncode == 2 and "pr-<tappa>.md" in bad.stderr
    assert _hook("bash_guard", {"tool_name": "Bash", "tool_input": {"command": "ls"}}).returncode == 0
    assert _hook("bash_guard", {}).returncode == 0  # input inatteso: non blocca


MUTATION_RUNS = [
    "py -3 -I scripts/mutazioni.py",
    "cd backend && uv run python ../scripts/mutazioni.py | tail -3",
    "uv run --with rich scripts/mutazioni.py",
    "py -3 -m mutazioni",
    "py -3 -c \"import sys; sys.path.insert(0, 'scripts'); import mutazioni as m; m.run(m.GUARDS[:1])\"",
    "cd scripts && py -3 - <<'EOF'\nimport mutazioni as m\nm.run(m.GUARDS[:1])\nEOF",
    "py -3 <<EOF\nfrom mutazioni import GUARDS, run as r\nr(GUARDS[:1])\nEOF",
    "py -3 -c 'import mutazioni; mutazioni.main()'",
    "bash -c 'py -3 -I scripts/mutazioni.py'",
    "bash -lc \"cd backend && uv run python ../scripts/mutazioni.py\"",
    "bash <<'EOF'\npy -3 -I scripts/mutazioni.py\nEOF",
    "py -s scripts/mutazioni.py",
]
MUTATION_MENTIONS = [
    "grep -n 'import mutazioni' scripts/mutazioni.py",
    "cat scripts/mutazioni.py",
    "git diff scripts/mutazioni.py && git add scripts/mutazioni.py",
    "git commit -m 'timeout py -3 scripts/mutazioni.py'",
    "timeout 600 uv run pytest tests/scripts/test_mutazioni.py -q",
    "uv run ruff check ../scripts/mutazioni.py",
    "py -3 -c \"x = 'import mutazioni; mutazioni.main()'\"",
    "py -3 -c 'import mutazioni as m; len(m.GUARDS)'",
    "py -3 - <<'EOF'\nimport subprocess, mutazioni\nsubprocess.run(['git', 'status'])\nlen(mutazioni.GUARDS)\nEOF",
    "py -3 -c 'from mutazioni import GUARDS; len(GUARDS)'",
    "bash -c 'grep -c GUARDS scripts/mutazioni.py'",
    "cat > nota.txt <<'EOF'\nimport mutazioni\npy scripts/mutazioni.py\nEOF",
    "py -3 -I altro.py scripts/mutazioni.py",
]


def _mutations_exit(command: str, tool: str = "Bash", **extra: object) -> int:
    return _hook("bash_guard", {"tool_name": tool, "tool_input": {"command": command, **extra}}).returncode


@pytest.mark.parametrize("command", MUTATION_RUNS)
def test_bash_guard_runs_mutations_only_in_background(command: str) -> None:
    assert _mutations_exit(command) == 2
    assert _mutations_exit(command, run_in_background=True) == 0
    if not command.startswith("cd "):
        assert _mutations_exit(f"timeout 600 {command}", run_in_background=True) == 2


@pytest.mark.parametrize("command", MUTATION_MENTIONS)
def test_bash_guard_lets_mentions_of_mutations_pass(command: str) -> None:
    assert _mutations_exit(command) == 0


@pytest.mark.parametrize("command", [
    "timeout 600 py -3 -c 'import mutazioni; mutazioni.main()'",
    "timeout 600 py -3 - <<'EOF'\nimport mutazioni as m\nm.run(m.GUARDS)\nEOF",
    "timeout -s KILL 600 bash -c 'py -3 -I scripts/mutazioni.py'",
    "bash -c 'timeout 600 py -3 -I scripts/mutazioni.py'",
])
def test_bash_guard_blocks_timed_mutations_even_in_background(command: str) -> None:
    assert _mutations_exit(command, run_in_background=True) == 2


def test_bash_guard_blocks_foreground_mutations_in_powershell() -> None:
    assert _mutations_exit("py -3 -I scripts\\mutazioni.py", "PowerShell") == 2
    assert _mutations_exit("py -3 -I scripts\\mutazioni.py", "PowerShell", run_in_background=True) == 0


def test_bash_guard_blocks_links_when_the_session_is_inside_a_worktree() -> None:
    inside, main = "C:\\repo\\.claude\\worktrees\\c0a", "C:\\repo"
    assert guard.problems("ln -s ../../../frontend/node_modules frontend/node_modules", cwd=inside)
    assert guard.problems("ln -s ../../../frontend/node_modules frontend/node_modules", cwd=main) == []
    assert "cartella principale" in guard.problems(BLOCKED["collaudo-giunzione"])[0]


def test_bash_guard_checks_only_links_in_powershell() -> None:
    cwd = "C:\\repo\\.claude\\worktrees\\c0a"
    junction = {"tool_name": "PowerShell", "cwd": cwd,
                "tool_input": {"command": "New-Item -ItemType Junction -Path a -Target C:\\repo\\frontend\\node_modules"}}
    bad = _hook("bash_guard", junction)
    assert bad.returncode == 2 and "cartella principale" in bad.stderr
    other = {"tool_name": "PowerShell", "cwd": cwd, "tool_input": {"command": "gh pr checks 12 --watch"}}
    assert _hook("bash_guard", other).returncode == 0  # le regole di Bash non valgono per PowerShell
    assert _hook("bash_guard", {**junction, "cwd": "C:\\repo"}).returncode == 0
    for text in ("git commit -m \"blocca mklink /J e New-Item -ItemType Junction\"",
                 "gh pr create --title x --body 'niente ln -s nei worktree'"):
        quoted = {"tool_name": "PowerShell", "cwd": cwd, "tool_input": {"command": text}}
        assert _hook("bash_guard", quoted).returncode == 0, text  # testo tra virgolette, non un comando
    via_cmd = {"tool_name": "PowerShell", "cwd": cwd, "tool_input": {"command": "cmd /c \"mklink /J a C:\\repo\""}}
    assert _hook("bash_guard", via_cmd).returncode == 2
    assert guard.links_in_worktree("New-Item -ItemType \"Junction\" -Path a -Target C:\\repo", cwd)


def test_the_messages_say_the_allowed_form(repo: Path) -> None:
    assert "py -3 -I - <<'EOF'" in guard.problems(BLOCKED["655"])[0]
    (repo / "a.txt").write_bytes(b"a\r\n")
    fix = next(p for p in stop.problems(repo) if "CRLF" in p)
    command = fix.split("`")[1]
    assert command.startswith("sed -i") and guard.problems(command) == []


def test_the_hooks_are_registered() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    for event, name in (("PreToolUse", "bash_guard.py"), ("Stop", "stop_guard.py")):
        commands = [h["command"] for group in settings["hooks"][event] for h in group["hooks"]]
        assert any(name in c for c in commands), (event, name)
    matchers = [g.get("matcher", "") for g in settings["hooks"]["PreToolUse"]
                if any("bash_guard.py" in h["command"] for h in g["hooks"])]
    assert any("PowerShell" in m.split("|") for m in matchers)  # le giunzioni si creano anche da PowerShell


def _git(cwd: Path, *args: str) -> None:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, timeout=30)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    remote, work = tmp_path / "remoto.git", tmp_path / "lavoro"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    _git(tmp_path, "clone", "-q", str(remote), str(work))
    _git(work, "config", "core.autocrlf", "false")
    (work / ".gitignore").write_bytes(b".claude/\n")
    (work / "a.txt").write_bytes(b"a\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "uno")
    _git(work, "push", "-q", "origin", "HEAD:main")
    _git(work, "branch", "-q", "--set-upstream-to=origin/main")
    return work


def test_stop_guard_passes_a_clean_repo(repo: Path) -> None:
    assert stop.problems(repo) == []
    (repo / "pr-e2.md").write_bytes(b"bozza\n")  # la bozza della PR resta non tracciata
    assert stop.problems(repo) == []


def test_stop_guard_11_reports_commits_not_pushed(repo: Path) -> None:
    (repo / "a.txt").write_bytes(b"b\n")
    _git(repo, "commit", "-qam", "due")
    assert any("push" in p for p in stop.problems(repo))
    _git(repo, "checkout", "-q", "-b", "senza-upstream", "--no-track")
    assert any("push" in p for p in stop.problems(repo))


def test_stop_guard_124_reports_files_left_in_the_root(repo: Path) -> None:
    (repo / "schermata.png").write_bytes(b"\x89PNG")
    assert any("schermata.png" in p for p in stop.problems(repo))


def test_stop_guard_389_reports_crlf_files(repo: Path) -> None:
    (repo / "a.txt").write_bytes(b"a\r\nb\r\n")
    assert any("CRLF" in p and "a.txt" in p for p in stop.problems(repo))


def test_stop_guard_blocks_only_once(repo: Path) -> None:
    (repo / "schermata.png").write_bytes(b"\x89PNG")
    first = _hook("stop_guard", {"cwd": str(repo)})
    assert first.returncode == 2 and "schermata.png" in first.stderr
    assert _hook("stop_guard", {"cwd": str(repo), "stop_hook_active": True}).returncode == 0
    assert _hook("stop_guard", {"cwd": str(repo / "inesistente")}).returncode == 0
