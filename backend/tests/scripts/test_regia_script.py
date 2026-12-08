"""`scripts/avvia-regia.sh` e `scripts/stato-lavori.sh` eseguiti davvero su un clone git finto, con `claude` e `gh`
finti (nessuna rete, nessuna sessione vera avviata)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.updates.gitrepo import commit, git, make_repos

ROOT = Path(__file__).parents[3]
AVVIA = ROOT / "scripts" / "avvia-regia.sh"
STATO = ROOT / "scripts" / "stato-lavori.sh"
REGIA = ROOT / "docs" / "ottimizzazione" / "regia.md"
CLAUDE = """#!/usr/bin/env bash
if [ "$1" = agents ]; then
  stato=$(cat "$(dirname "$0")/stato" 2>/dev/null || echo working)
  printf '[\\n  {\\n    "id": "00000000",\\n    "state": "done"\\n  },\\n  {\\n    "id": "ab12cd34",\\n    "state": "%s"\\n  }\\n]\\n' "$stato"
  exit 0
fi
pwd > "$(dirname "$0")/claude-cwd"
for a in "$@"; do printf '%s\\0' "$a"; done > "$(dirname "$0")/claude-args"
echo "Sessione avviata in background: ab12cd34"
echo "Per seguirla: claude attach ab12cd34"
"""


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")  # Git Bash e non il bash di WSL, che non vede C:\
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


def _fake(bin_dir: Path, name: str, text: str) -> None:
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / name).write_text(text, encoding="utf-8", newline="\n")
    (bin_dir / name).chmod(0o755)


def _run(script: Path, cwd: Path, bin_dir: Path, *args: str,
         extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}", **(extra_env or {})}
    return subprocess.run([BASH or "", str(script), *args], cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120, check=False)


@pytest.fixture
def brief(tmp_path: Path) -> Path:
    _fake(tmp_path / "bin", "claude", CLAUDE)
    path = tmp_path / "brief.md"
    path.write_text("Sessione finta di prova.\nSecondo rigo del brief.\n", encoding="utf-8")
    return path


def test_dry_run_prints_brief_blank_line_and_rules_without_launching(brief: Path, tmp_path: Path) -> None:
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "--dry-run", "prova", str(brief))
    assert out.returncode == 0, out.stderr
    rules = REGIA.read_text(encoding="utf-8")
    assert out.stdout.rstrip("\n") == ("Sessione finta di prova.\nSecondo rigo del brief.\n\n" + rules).rstrip("\n")
    assert not (tmp_path / "bin" / "claude-args").exists()


def test_launch_prints_only_the_session_id(brief: Path, tmp_path: Path) -> None:
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "prova", str(brief))
    assert out.returncode == 0, out.stderr
    assert out.stdout == "ab12cd34\n"
    args = (tmp_path / "bin" / "claude-args").read_text(encoding="utf-8").split("\0")[:-1]
    assert args[:7] == ["--bg", "-n", "prova", "--model", "sonnet", "--permission-mode", "auto"]
    # senza server MCP (anche quelli dei plugin): ~0,2 GB l'uno risparmiati per sessione
    assert args[7:10] == ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
    # `--mcp-config` accetta più valori: senza `--` il brief diventa un suo valore e la sessione fallisce (07/12/2026)
    assert args[10] == "--"
    assert args[11].startswith("Sessione finta di prova.") and "Regole comuni delle sessioni di regia" in args[11]


def test_opus_flag_launches_with_opus(brief: Path, tmp_path: Path) -> None:
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "--opus", "prova", str(brief))
    assert out.returncode == 0 and out.stdout == "ab12cd34\n", out.stderr
    args = (tmp_path / "bin" / "claude-args").read_text(encoding="utf-8").split("\0")[:-1]
    assert args[3:5] == ["--model", "opus"]


def test_missing_brief_stops_before_launching(brief: Path, tmp_path: Path) -> None:
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "prova", str(tmp_path / "manca.md"))
    assert out.returncode != 0 and "non esiste" in out.stdout + out.stderr
    assert not (tmp_path / "bin" / "claude-args").exists()


def test_long_brief_warns_but_does_not_block(brief: Path, tmp_path: Path) -> None:
    brief.write_text("".join(f"riga {i}\n" for i in range(30)), encoding="utf-8")
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "--dry-run", "prova", str(brief))
    assert out.returncode == 0 and "30 righe" in out.stderr and out.stdout.startswith("riga 0\n")


def test_failed_start_exits_with_error_and_prints_detail(brief: Path, tmp_path: Path) -> None:
    (tmp_path / "bin" / "stato").write_text("failed", encoding="utf-8")
    job = tmp_path / "home" / ".claude" / "jobs" / "ab12cd34"
    job.mkdir(parents=True)
    (job / "state.json").write_text('{\n  "state": "failed",\n  "detail": "brief troppo lungo per la sessione"\n}\n',
                                    encoding="utf-8")
    home = {"HOME": str(tmp_path / "home"), "USERPROFILE": str(tmp_path / "home")}
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "prova", str(brief), extra_env=home)
    assert out.returncode != 0 and out.stdout == ""
    assert "brief troppo lungo per la sessione" in out.stderr and "ab12cd34" in out.stderr


def test_session_done_at_once_is_also_an_error(brief: Path, tmp_path: Path) -> None:
    (tmp_path / "bin" / "stato").write_text("done", encoding="utf-8")
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "prova", str(brief),
               extra_env={"HOME": str(tmp_path / "vuota"), "USERPROFILE": str(tmp_path / "vuota")})
    assert out.returncode != 0 and out.stdout == "" and "terminata subito" in out.stderr


def test_unknown_state_waits_briefly_then_prints_id(brief: Path, tmp_path: Path) -> None:
    (tmp_path / "bin" / "stato").write_text("starting", encoding="utf-8")
    out = _run(AVVIA, tmp_path, tmp_path / "bin", "prova", str(brief), extra_env={"AVVIA_REGIA_TENTATIVI": "2"})
    assert out.returncode == 0 and out.stdout == "ab12cd34\n"


def test_launch_from_secondary_worktree_starts_in_main_worktree(app: Path, tmp_path: Path, brief: Path) -> None:
    second = tmp_path / "app-b"
    git(app, "worktree", "add", "-q", str(second), "-b", "tappa-b")
    out = _run(AVVIA, second, tmp_path / "bin", "prova", str(brief))
    assert out.returncode == 0 and out.stdout == "ab12cd34\n", out.stderr
    cwd = (tmp_path / "bin" / "claude-cwd").read_text(encoding="utf-8").strip()
    assert Path(cwd).name == app.name


def test_launch_from_main_worktree_stays_there(app: Path, tmp_path: Path, brief: Path) -> None:
    out = _run(AVVIA, app, tmp_path / "bin", "prova", str(brief))
    assert out.returncode == 0, out.stderr
    assert Path((tmp_path / "bin" / "claude-cwd").read_text(encoding="utf-8").strip()).name == app.name


def test_without_arguments_prints_usage(brief: Path, tmp_path: Path) -> None:
    out = _run(AVVIA, tmp_path, tmp_path / "bin")
    assert out.returncode == 2 and "Uso:" in out.stdout


ERRORI = """| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Primo | Medio | F1 | Regola |
| 2 | Secondo | Banale | Progettazione (Carlo) | Regola |
"""
ERRORI_TAPPA = """| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| J2-9 | Terzo | Grave | J2 | Regola |
"""
GH_PRS = r"""#!/usr/bin/env bash
case "$*" in
  *"pr list"*) for i in 1 2 3 4 5 6; do printf '%s\t%s\t%s\t%s\t%s\t%s\n' "8$i" "Città più lunga del previsto per il titolo n. $i" 6 1 1 $((i-1)); done ;;
  *"run list"*"queued"*) echo "17 60" ;;
  *"run list"*"in_progress"*) echo "2 3" ;;
  *) exit 1 ;;
esac
"""


@pytest.fixture
def app(tmp_path: Path) -> Path:
    app, _ = make_repos(tmp_path)
    _fake(tmp_path / "bin", "gh", "#!/usr/bin/env bash\nexit 0\n")
    return app


def test_clean_repo_shows_nothing_open(app: Path, tmp_path: Path) -> None:
    out = _run(STATO, app, tmp_path / "bin")
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert lines[0] == "PR aperte: 0" and "Coda CI: vuota" in lines
    assert "Worktree oltre al principale: 0" in lines and "Branch locali oltre a main: 0" in lines
    assert "main: allineato a origin/main" in lines
    assert lines[-1] == "Errori: 0 totali (0 miei)"


def test_busy_repo_fits_in_ten_lines_and_writes_nothing(app: Path, tmp_path: Path) -> None:
    _fake(tmp_path / "bin", "gh", GH_PRS)
    (app / "docs" / "ottimizzazione").mkdir(parents=True)
    (app / "docs" / "ottimizzazione" / "errori.md").write_text(ERRORI, encoding="utf-8")
    (app / "docs" / "ottimizzazione" / "errori-J2.md").write_text(ERRORI_TAPPA, encoding="utf-8")
    commit(app, "locale.txt", "solo qui\n", "Commit solo locale")
    git(app, "branch", "tappa-a")
    git(app, "worktree", "add", "-q", str(tmp_path / "app-b"), "-b", "tappa-b")
    before = git(app, "status", "--porcelain"), git(app, "branch", "--list"), git(app, "worktree", "list")
    out = _run(STATO, app, tmp_path / "bin")
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert len(lines) <= 10, out.stdout
    assert lines[0] == "PR aperte: 6"
    assert lines[1].startswith("  #81 Città più lunga") and lines[1].endswith("verdi 6, rossi 1, in corso 1")
    assert lines[1].endswith("verdi 6, rossi 1, in corso 1"), lines[1]  # aperta da 0 giorni: non ferma
    assert lines[3].endswith("in corso 1, ferma da 2g"), lines[3]
    assert "  … altre 3" in lines
    assert "Coda CI: 17 in coda, 2 in corso; il più vecchio in coda attende 60 min" in lines
    assert "Worktree oltre al principale: 1 (app-b)" in lines
    assert "Branch locali oltre a main: 2 (tappa-a tappa-b)" in lines
    assert "main: 1 avanti, 0 indietro rispetto a origin/main" in lines
    assert lines[-1] == "Errori: 3 totali (1 miei)"
    assert (git(app, "status", "--porcelain"), git(app, "branch", "--list"), git(app, "worktree", "list")) == before


def _link(target: Path, path: Path) -> None:
    """Giunzione su Windows (come `New-Item -ItemType Junction`), collegamento simbolico altrove."""
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(target), str(path))
    else:
        path.symlink_to(target, target_is_directory=True)


def test_links_inside_worktrees_are_reported_before_removal(app: Path, tmp_path: Path) -> None:
    (app / "frontend" / "node_modules" / "pacchetto").mkdir(parents=True)
    worktree = tmp_path / "app-b"
    git(app, "worktree", "add", "-q", str(worktree), "-b", "tappa-b")
    (worktree / "frontend").mkdir()
    (worktree / "frontend" / "node_modules").mkdir()  # una cartella vera non si segnala
    git(app, "worktree", "add", "-q", str(tmp_path / "app-c"), "-b", "tappa-c")
    link = tmp_path / "app-c" / "frontend" / "node_modules"
    link.parent.mkdir()
    _link(app / "frontend" / "node_modules", link)
    try:
        out = _run(STATO, app, tmp_path / "bin")
    finally:
        os.rmdir(link) if os.name == "nt" else link.unlink()  # mai attraverso il collegamento
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert len(lines) <= 10, out.stdout
    worktrees = next(x for x in lines if x.startswith("Worktree oltre al principale: 2"))
    assert "collegamenti da togliere prima di rimuoverli: app-c/frontend/node_modules" in worktrees, worktrees
    assert "app-b/" not in worktrees
    assert (app / "frontend" / "node_modules" / "pacchetto").is_dir()
