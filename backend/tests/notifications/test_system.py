"""Avvisi del sistema operativo (spec funzioni prima del collaudo §2.5, T5): il testo non entra mai nello script.

Nessun processo vero: `_launch` è sempre un esecutore finto (anche il fixture autouse di `conftest.py`)."""

import subprocess
from typing import Any

import pytest

from searchjob.core.config import settings
from searchjob.notifications import system

MALICIOUS = ['"); Remove-Item x; "', "' & calc", "$(calc)", "`calc`", "-e do shell script \"calc\""]
PLATFORMS = ("win32", "darwin", "linux")


@pytest.fixture()
def launched(monkeypatch: pytest.MonkeyPatch) -> list[tuple[list[str], dict[str, str]]]:
    calls: list[tuple[list[str], dict[str, str]]] = []
    monkeypatch.setattr(settings, "SYSTEM_NOTICES", True)
    monkeypatch.setattr(system, "_launch", lambda argv, env: calls.append((argv, env)))
    monkeypatch.setattr(system.shutil, "which", lambda name: f"/bin/{name}")
    system._recent.clear()
    return calls


@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("bad", MALICIOUS)
def test_malicious_title_never_enters_the_script(launched: list[Any], platform: str, bad: str) -> None:
    assert system.show("Sviluppatore", "Domani alle 10:00", platform=platform)
    assert system.show(bad, bad, platform=platform)
    (normal, normal_env), (evil, evil_env) = launched
    if platform == "win32":
        assert evil == normal  # stesso script, stessi argomenti: il testo sta solo nell'ambiente
        assert evil_env[system.TITLE_VAR] == system.clean(bad, system.TITLE_MAX)
        assert evil_env[system.BODY_VAR] == system.clean(bad, system.BODY_MAX)
        assert all(bad not in part for part in evil)
    else:
        assert evil[:-2] == normal[:-2]  # stesso comando: il testo arriva solo come ultimi due argomenti
        assert evil[-2:] == [system.clean(bad, system.TITLE_MAX), system.clean(bad, system.BODY_MAX)]
        assert all(bad not in part for part in evil[:-2])
        assert system.TITLE_VAR not in evil_env


def test_option_like_text_is_never_read_as_an_option(launched: list[Any]) -> None:
    """osascript legge le opzioni con getopt: un titolo che comincia con «-e» diventerebbe uno script."""
    system.show("-e do shell script", "--help", platform="darwin")
    argv, _ = launched[0]
    assert not argv[-2].startswith("-") and not argv[-1].startswith("-")
    system.show("-e x", "-y", platform="linux")
    argv, _ = launched[1]
    assert argv[-3] == "--"  # notify-send: fine delle opzioni prima del testo


def test_control_characters_removed_and_text_cut(launched: list[Any]) -> None:
    title = "Riga\r\nnuova\x00\x1b[31m‮al contrario\t" + "x" * 200
    assert system.clean(title, 80) == ("Riga nuova [31m al contrario " + "x" * 200)[:80]
    assert len(system.clean("y" * 500, system.BODY_MAX)) == 200
    system.show(title, "a\nb", platform="win32")
    _, env = launched[0]
    assert "\x00" not in env[system.TITLE_VAR] and "\n" not in env[system.TITLE_VAR] and env[system.BODY_VAR] == "a b"


def test_environment_is_an_allow_list(launched: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Regola 126: il processo non eredita chiavi e token dell'app."""
    monkeypatch.setenv("SECRET_KEY", "segreto-finto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chiave-finta")
    system.show("Titolo", "Testo", platform="win32")
    _, env = launched[0]
    assert "SECRET_KEY" not in env and "ANTHROPIC_API_KEY" not in env
    assert set(env) <= {*system.ENV_ALLOWED, system.TITLE_VAR, system.BODY_VAR, system.LINK_VAR}


def test_missing_command_returns_false(launched: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(system.shutil, "which", lambda name: None)
    assert system.show("Titolo", "Testo", platform="linux") is False
    assert system.show("Titolo", "Testo", platform="sunos") is False
    assert launched == []


def test_switched_off_launches_nothing(launched: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "SYSTEM_NOTICES", False)
    assert system.show("Titolo", "Testo") is False
    assert launched == []


def test_launch_failure_returns_false(launched: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(argv: list[str], env: dict[str, str]) -> None:
        raise OSError("finto")

    monkeypatch.setattr(system, "_launch", broken)
    assert system.show("Titolo", "Testo", platform="linux") is False


def test_burst_is_capped(launched: list[Any]) -> None:
    """Una ricerca con 20 annunci sopra soglia non apre 20 avvisi: dopo il tetto restano solo quelli in app."""
    shown = [system.show(f"Annuncio {i}", "", platform="linux") for i in range(10)]
    assert shown.count(True) == system.BURST and len(launched) == system.BURST


def test_priority_passes_the_cap(launched: list[Any]) -> None:
    """Colloqui e scadenze non si perdono dietro una raffica di annunci sopra soglia."""
    for i in range(system.BURST + 2):
        system.show(f"Annuncio {i}", "", platform="linux")
    assert system.show("Colloquio domani alle 10:00", "", platform="linux", priority=True)


BAD_LINKS = ["//evil.example/x", "javascript:alert(1)", "https://evil.example/", "/x\r\ny", "/a b", "/x'\"<>",
             "\\\\evil\\share", "/x`calc`", "/x$(calc)", "", None, "/" + "a" * 400, "/%0d%0a"]


@pytest.mark.parametrize("bad", BAD_LINKS)
def test_link_only_a_local_path(monkeypatch: pytest.MonkeyPatch, bad: str | None) -> None:
    monkeypatch.setattr(settings, "FRONTEND_HOST", "http://localhost:5173")
    assert system.local_url(bad) is None


def test_link_of_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "FRONTEND_HOST", "http://localhost:5173/")
    assert system.local_url("/candidature?app=1a-2b#colloquio-20261208T0800") == \
        "http://localhost:5173/candidature?app=1a-2b#colloquio-20261208T0800"
    monkeypatch.setattr(settings, "FRONTEND_HOST", "http://evil.example")
    assert system.local_url("/candidature") is None  # il clic apre solo l'app su questo PC


@pytest.mark.parametrize("bad", BAD_LINKS[:4])
def test_link_travels_in_the_environment(launched: list[Any], monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    monkeypatch.setattr(settings, "FRONTEND_HOST", "http://localhost:5173")
    system.show("Titolo", "Testo", platform="win32")
    system.show("Titolo", "Testo", platform="win32", link="/annunci?annuncio=1")
    system.show("Titolo", "Testo", platform="win32", link=bad)
    (plain, plain_env), (linked, linked_env), (evil, evil_env) = launched
    assert plain == linked == evil  # lo script non cambia: il link sta solo nell'ambiente
    assert linked_env[system.LINK_VAR] == "http://localhost:5173/annunci?annuncio=1"
    assert system.LINK_VAR not in plain_env and system.LINK_VAR not in evil_env


def test_toast_is_signed_and_opens_the_link() -> None:
    script = system.POWERSHELL_SCRIPT
    assert "'attribution'" in script and "CreateTextNode('SearchJob')" in script
    assert f"SetAttribute('launch', $env:{system.LINK_VAR})" in script and "'protocol'" in script


def test_runner_uses_no_shell_and_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_run(argv: list[str], **kw: Any) -> None:
        seen.update(kw, argv=argv)

    monkeypatch.setattr(system.subprocess, "run", fake_run)
    system._run(["/bin/notify-send", "--", "t", "b"], {"PATH": "/bin"})
    assert seen["argv"] == ["/bin/notify-send", "--", "t", "b"] and seen.get("shell", False) is False
    assert seen["env"] == {"PATH": "/bin"} and seen["timeout"] == system.TIMEOUT
    assert seen["stdin"] is subprocess.DEVNULL and seen["stdout"] is subprocess.DEVNULL


def test_runner_swallows_timeouts(monkeypatch: pytest.MonkeyPatch) -> None:
    def slow(argv: list[str], **kw: Any) -> None:
        raise subprocess.TimeoutExpired(argv, 1)

    monkeypatch.setattr(system.subprocess, "run", slow)
    system._run(["/bin/notify-send"], {})  # nessuna eccezione nel thread
