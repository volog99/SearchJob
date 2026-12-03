"""Controllo della versione nuova (spec otto funzioni §2.7) su repository git finti: nessuna rete."""

from pathlib import Path

from searchjob.updates.check import MAX_TITLES, NO_GIT, check
from tests.updates.gitrepo import commit, git, make_repos, publish


def test_up_to_date_clone_has_nothing_new(tmp_path: Path) -> None:
    app, _ = make_repos(tmp_path)
    result = check(app)
    assert result.ok and result.behind == 0 and result.commits == [] and result.problem is None


def test_new_commits_on_remote_are_listed_newest_first(tmp_path: Path) -> None:
    app, publisher = make_repos(tmp_path)
    publish(publisher, "Correzione del CV", "Nuova fonte di annunci")
    result = check(app)
    assert result.ok and result.behind == 2
    assert result.commits == ["Nuova fonte di annunci", "Correzione del CV"]
    assert result.problem is None
    assert git(app, "rev-parse", "HEAD") != git(publisher, "rev-parse", "HEAD")  # il controllo non aggiorna


def test_at_most_ten_titles(tmp_path: Path) -> None:
    app, publisher = make_repos(tmp_path)
    publish(publisher, *[f"Modifica {i}" for i in range(12)])
    result = check(app)
    assert result.behind == 12 and len(result.commits) == MAX_TITLES == 10


def test_folder_without_git_is_not_updatable(tmp_path: Path) -> None:
    result = check(tmp_path)
    assert not result.ok and "clone git" in (result.problem or "")


def test_unreachable_remote_is_a_problem_not_a_crash(tmp_path: Path) -> None:
    app, _ = make_repos(tmp_path)
    git(app, "remote", "set-url", "origin", str(tmp_path / "sparito.git"))
    result = check(app)
    assert not result.ok and "rete" in (result.problem or "")


def test_local_changes_block_the_update(tmp_path: Path) -> None:
    app, publisher = make_repos(tmp_path)
    publish(publisher, "Novità")
    (app / "LEGGIMI.txt").write_text("cambiato a mano\n", encoding="utf-8")
    result = check(app)
    assert result.ok and result.behind == 1 and "modifiche locali" in (result.problem or "")


def test_own_commits_block_the_update(tmp_path: Path) -> None:
    app, publisher = make_repos(tmp_path)
    publish(publisher, "Novità")
    commit(app, "mio.txt", "personalizzazione\n", "Personalizzazione")
    result = check(app)
    assert result.ok and result.behind == 1 and "modifiche proprie" in (result.problem or "")


def test_untracked_files_do_not_block(tmp_path: Path) -> None:
    app, publisher = make_repos(tmp_path)
    publish(publisher, "Novità")
    (app / "appunti.txt").write_text("file mio, non di git\n", encoding="utf-8")
    assert check(app).problem is None


def test_fake_runner_sees_only_git_commands(tmp_path: Path) -> None:
    """Il controllo chiama solo git (fetch, conteggi, titoli): nessun dato dell'utente va in rete."""
    (tmp_path / ".git").mkdir()
    calls: list[list[str]] = []

    def run(args: list[str]) -> tuple[int, str]:
        calls.append(args)
        return 0, {"rev-list": "0\t1\n", "log": "Titolo\n"}.get(args[0], "")

    result = check(tmp_path, run)
    assert result.behind == 1 and result.commits == ["Titolo"]
    assert [c[0] for c in calls] == ["fetch", "rev-list", "status", "log"]


def test_missing_git_is_explained(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    result = check(tmp_path, lambda args: (NO_GIT, ""))
    assert not result.ok and "Git non è installato" in (result.problem or "")
