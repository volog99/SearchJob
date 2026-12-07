"""Versione personale (spec pulizia §2, decisione 1 della §7): la copia non è un repo git; la versione nuova si cerca nel
repo di sviluppo indicato dall'indice della copia, confrontando il commit della copia con `main`. Nessuna rete."""

import json
from pathlib import Path

from searchjob.updates.check import NO_GIT, PERSONAL_INDEX, check
from tests.updates.gitrepo import commit, git


def _dev_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "SearchJob-sviluppo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    first = commit(repo, "a.txt", "1\n", "Prima versione")
    return repo, first


def _copy(tmp_path: Path, index: dict[str, object] | str) -> Path:
    app = tmp_path / "SearchJob"
    app.mkdir()
    text = index if isinstance(index, str) else json.dumps(index)
    (app / PERSONAL_INDEX).write_text(text, encoding="utf-8")
    return app


def test_copy_up_to_date_has_nothing_new(tmp_path: Path) -> None:
    repo, first = _dev_repo(tmp_path)
    result = check(_copy(tmp_path, {"commit": first, "ref": "main", "sorgente": repo.as_posix(), "file": []}))
    assert result.ok and result.behind == 0 and result.problem is None


def test_new_commits_on_main_are_offered(tmp_path: Path) -> None:
    repo, first = _dev_repo(tmp_path)
    commit(repo, "a.txt", "2\n", "Seconda versione")
    commit(repo, "a.txt", "3\n", "Terza versione")
    result = check(_copy(tmp_path, {"commit": first, "ref": "main", "sorgente": repo.as_posix(), "file": []}))
    assert result.ok and result.behind == 2 and result.problem is None
    assert result.commits == ["Terza versione", "Seconda versione"]


def test_missing_dev_folder_is_explained(tmp_path: Path) -> None:
    result = check(_copy(tmp_path, {"commit": "abc1234", "sorgente": (tmp_path / "non-c-e").as_posix(), "file": []}))
    assert not result.ok and result.problem and "cartella di sviluppo" in result.problem


def test_unreadable_index_is_explained(tmp_path: Path) -> None:
    result = check(_copy(tmp_path, "{rotto"))
    assert not result.ok and result.problem and "Aggiorna SearchJob.bat" in result.problem


def test_option_like_values_never_reach_git(tmp_path: Path) -> None:
    repo, _ = _dev_repo(tmp_path)
    calls: list[list[str]] = []
    app = _copy(tmp_path, {"commit": "--output=x", "ref": "main", "sorgente": repo.as_posix(), "file": []})
    result = check(app, run=lambda args: (calls.append(args), (0, "0"))[1])
    assert not result.ok and calls == []
    app2 = tmp_path / "altra"
    app2.mkdir()
    (app2 / PERSONAL_INDEX).write_text(json.dumps({"commit": "abc1234", "ref": "-c", "sorgente": repo.as_posix()}),
                                       encoding="utf-8")
    assert not check(app2, run=lambda args: (calls.append(args), (0, "0"))[1]).ok and calls == []


def test_missing_git_is_explained(tmp_path: Path) -> None:
    repo, first = _dev_repo(tmp_path)
    app = _copy(tmp_path, {"commit": first, "ref": "main", "sorgente": repo.as_posix(), "file": []})
    result = check(app, run=lambda args: (NO_GIT, ""))
    assert not result.ok and result.problem and "Git non è installato" in result.problem


def test_a_branch_merged_and_deleted_falls_back_to_main(tmp_path: Path) -> None:
    """Copia nata da un ramo poi unito e cancellato: le novità si contano su main, come fa poi lo script."""
    repo, first = _dev_repo(tmp_path)
    commit(repo, "a.txt", "2\n", "Seconda versione")
    app = _copy(tmp_path, {"commit": first, "ref": "ramo-cancellato", "sorgente": repo.as_posix(), "file": []})
    result = check(app)
    assert result.ok and result.behind == 1 and result.commits == ["Seconda versione"]


def test_commit_not_in_the_dev_repo_is_a_problem_not_a_crash(tmp_path: Path) -> None:
    repo, _ = _dev_repo(tmp_path)
    app = _copy(tmp_path, {"commit": "0" * 40, "ref": "main", "sorgente": repo.as_posix(), "file": []})
    result = check(app)
    assert not result.ok and result.problem and "non contiene la versione in uso" in result.problem
