"""Repository git finti per le prove dell'aggiornamento: un «GitHub» locale (repository bare), una copia che
pubblica e il clone dell'app. Nessuna rete."""

import subprocess
from pathlib import Path

IDENTITY = ["-c", "user.name=Prova", "-c", "user.email=prova@example.com", "-c", "commit.gpgsign=false",
            "-c", "core.autocrlf=false", "-c", "init.defaultBranch=main"]


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", *IDENTITY, "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def commit(repo: Path, name: str, text: str, title: str) -> str:
    (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", title)
    return git(repo, "rev-parse", "HEAD")


def make_repos(tmp: Path) -> tuple[Path, Path]:
    """(clone dell'app, copia che pubblica): il clone segue `origin/main` ed è allineato."""
    origin = tmp / "origin.git"
    subprocess.run(["git", *IDENTITY, "init", "-q", "--bare", str(origin)], check=True)
    publisher = tmp / "pubblica"
    subprocess.run(["git", *IDENTITY, "clone", "-q", str(origin), str(publisher)], check=True, capture_output=True)
    git(publisher, "checkout", "-q", "-b", "main")
    commit(publisher, "LEGGIMI.txt", "versione 1\n", "Prima versione")
    git(publisher, "push", "-q", "-u", "origin", "main")
    app = tmp / "app"
    subprocess.run(["git", *IDENTITY, "clone", "-q", str(origin), str(app)], check=True, capture_output=True)
    return app, publisher


def publish(publisher: Path, *titles: str) -> None:
    for title in titles:
        commit(publisher, title.replace(" ", "_") + ".txt", f"{title}\n", title)
    git(publisher, "push", "-q", "origin", "main")
