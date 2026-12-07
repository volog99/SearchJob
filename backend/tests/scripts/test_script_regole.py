"""Script che chiudono un errore del registro, eseguiti davvero: `commit.sh` (29) e `attendi-ci.sh` (372, 399)."""

import shutil
from pathlib import Path

import pytest

from tests.scripts.test_regia_script import BASH, _fake, _run
from tests.updates.gitrepo import git, make_repos

ROOT = Path(__file__).parents[3]
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


def test_29_commit_sh_also_commits_files_in_the_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_TRAILER", "1")
    _, work = make_repos(tmp_path)
    (work / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "commit.sh", work / "scripts" / "commit.sh")
    git(work, "config", "user.name", "t")
    git(work, "config", "user.email", "t@example.com")
    (work / "README.md").write_text("modifica nella radice\n", encoding="utf-8", newline="\n")
    (tmp_path / "bin").mkdir()
    out = _run(work / "scripts" / "commit.sh", work, tmp_path / "bin", "prova")
    assert out.returncode == 0, out.stderr
    assert git(work, "status", "--porcelain").strip() == ""


# `gh` finto: registra le chiamate; `run list` risponde vuoto le prime N volte
GH = """#!/usr/bin/env bash
dir=$(dirname "$0")
echo "$*" >> "$dir/chiamate"
case "$1 $2" in
  "pr view") echo abc123 ;;
  "run list") [ "$(grep -c '^run list' "$dir/chiamate")" -gt "$(cat "$dir/vuoti")" ] && echo 99 || true ;;
  "pr checks")
    case "$*" in
      *select*) echo 0 ;;  # il --jq dei controlli non verdi
      *length*) echo 5 ;;  # il --jq del totale
      *) echo "tutto verde" ;;
    esac ;;
esac
"""


def _attendi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, empty: int) -> tuple[int, list[str]]:
    _fake(tmp_path / "bin", "gh", GH)
    (tmp_path / "bin" / "vuoti").write_text(str(empty), encoding="utf-8")
    monkeypatch.setenv("ATTESA_GIRI", "3")
    monkeypatch.setenv("ATTESA_PAUSA", "0")
    out = _run(ROOT / "scripts" / "attendi-ci.sh", tmp_path, tmp_path / "bin", "12")
    calls = (tmp_path / "bin" / "chiamate").read_text(encoding="utf-8").splitlines()
    # le letture del run «Verifica» (avvio fallito) hanno test propri: test_run_avvio.py
    return out.returncode, [c for c in calls if "--workflow" not in c and not c.startswith("run view")]


def test_372_399_waits_for_the_checks_to_be_registered(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, calls = _attendi(tmp_path, monkeypatch, empty=2)
    assert code == 0
    assert [c.split()[1] for c in calls][:4] == ["view", "list", "list", "list"]
    assert {c.split()[1] for c in calls[4:]} == {"checks"} and calls[4:]  # attesa, --watch e lettura dell'esito


def test_372_399_no_checks_is_not_green(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, calls = _attendi(tmp_path, monkeypatch, empty=99)
    assert code == 4 and not any(c.startswith("pr checks") for c in calls)  # 4: nessun run (_run_avvio.sh)


def test_commit_sh_refuses_a_leftover_mutation_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_TRAILER", "1")
    _, work = make_repos(tmp_path)
    (work / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "commit.sh", work / "scripts" / "commit.sh")
    shutil.copy(ROOT / ".gitignore", work / ".gitignore")
    (work / "scripts" / "x.py.mutazione").write_text("originale", encoding="utf-8", newline="")
    assert git(work, "check-ignore", "scripts/x.py.mutazione").strip()
    (tmp_path / "bin").mkdir()
    head = git(work, "rev-parse", "HEAD")
    out = _run(work / "scripts" / "commit.sh", work, tmp_path / "bin", "prova")
    assert out.returncode == 1 and "x.py.mutazione" in out.stderr
    assert git(work, "rev-parse", "HEAD") == head


def test_commit_sh_refuses_an_error_entry_without_a_control(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Il controllo del registro gira già al commit, non solo nella CI «Documenti»."""
    monkeypatch.setenv("NO_TRAILER", "1")
    _, work = make_repos(tmp_path)
    (work / "scripts").mkdir()
    for name in ("commit.sh", "controlla_errori.py", "copertura_errori.py"):
        shutil.copy(ROOT / "scripts" / name, work / "scripts" / name)
    folder = work / "docs" / "ottimizzazione"
    folder.mkdir(parents=True)
    row = "| 1 | Voce senza controllo | Banale | x | Stare attenti |\n"
    (folder / "errori-x.md").write_text(row, encoding="utf-8", newline="\n")
    (tmp_path / "bin").mkdir()
    head = git(work, "rev-parse", "HEAD")
    out = _run(work / "scripts" / "commit.sh", work, tmp_path / "bin", "prova")
    assert out.returncode == 1 and "senza controllo" in out.stderr, out.stderr
    assert git(work, "rev-parse", "HEAD") == head


# Gli schemi E2E degli errori originali, uno per riga: `e2e-schemi.sh` li deve trovare tutti.
FRAGILE = """test("x", async ({ page }) => {
  await page.mouse.down()
  await page.waitForLoadState("networkidle")
  await box.uncheck()
  if (await name.isVisible()) await name.click()
  await expect(page.getByText("nuovo")).toBeVisible()
  await page.getByText(/Salvato alle/).click()
  await expect(page.getByText(/Salvato/).first()).toBeVisible()
  await new Promise((r) => setTimeout(r, 2000))
  const shown = await name.isVisible()
})
"""
SOUND = """test("x", async ({ page }) => {
  await handle.hover()
  await page.mouse.down()
  await box.click()
  await expect(page.getByText("nuovo", { exact: true })).toBeVisible()
  await bar.getByText(/Salvato alle/).click()
  const first = await name.isVisible() // e2e-schemi: ok, dopo il waitFor
})
"""


def test_50_135_199_306_315_319_632_e2e_patterns_are_refused(tmp_path: Path) -> None:
    (tmp_path / "bin").mkdir()
    for name, text in (("fragile.spec.ts", FRAGILE), ("sound.spec.ts", SOUND)):
        (tmp_path / name).write_text(text, encoding="utf-8", newline="")
    script = ROOT / "scripts" / "e2e-schemi.sh"
    out = _run(script, tmp_path, tmp_path / "bin", (tmp_path / "fragile.spec.ts").as_posix())
    assert out.returncode == 1
    for number in (50, 135, 199, 306, 315, 319, 632):
        assert f"errore {number})" in out.stdout
    assert out.stdout.count("errore 315)") == 2  # anche /Salvato/, che trova la barra di stato
    assert out.stdout.count("errore 199)") == 2  # nel `if` e assegnato a una variabile
    ok = _run(script, tmp_path, tmp_path / "bin", (tmp_path / "sound.spec.ts").as_posix())
    assert ok.returncode == 0, ok.stdout
