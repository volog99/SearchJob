"""Adattatore «abbonamento» Claude: solo sottoprocesso finto, mai il vero `claude`."""

import json
import os
import subprocess
import tempfile
from typing import Any

import pytest

from searchjob.ai.providers import claude_cli
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.providers.claude_cli import ClaudeCliProvider

OK_JSON = json.dumps({"type": "result", "is_error": False, "result": '{"risposta": "ciao"}',
                      "usage": {"input_tokens": 10, "cache_read_input_tokens": 5, "output_tokens": 7},
                      "total_cost_usd": 0.12})


class FakeRun:
    """Sostituisce `claude_cli._execute`: registra la chiamata e restituisce l'esito scelto."""

    def __init__(self, stdout: str = OK_JSON, returncode: int = 0, stderr: str = "",
                 exc: Exception | None = None) -> None:
        self.stdout, self.returncode, self.stderr, self.exc = stdout, returncode, stderr, exc
        self.calls: list[dict[str, Any]] = []

    def __call__(self, args: list[str], stdin: str | None, timeout: float,
                 cwd: str) -> subprocess.CompletedProcess[str]:
        self.calls.append({"args": args, "input": stdin, "timeout": timeout, "cwd": cwd, "env": claude_cli._env(),
                           "cwd_existed": os.path.isdir(cwd)})
        if self.exc:
            raise self.exc
        return subprocess.CompletedProcess(args, self.returncode, self.stdout, self.stderr)


@pytest.fixture()
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeRun:
    run = FakeRun()
    monkeypatch.setattr(claude_cli.shutil, "which", lambda name: "/finto/bin/claude" if name == "claude" else None)
    monkeypatch.setattr(claude_cli, "_execute", run)
    return run


def test_private_workdir_and_isolation_flags(fake: FakeRun) -> None:
    ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="")
    call = fake.calls[0]
    assert call["cwd_existed"] and call["cwd"] != tempfile.gettempdir()
    assert not os.path.exists(call["cwd"])  # cancellata a fine chiamata
    args = call["args"]
    for flag in ("--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"):
        assert flag in args
    assert json.loads(args[args.index("--mcp-config") + 1]) == {"mcpServers": {}}
    assert "--bare" not in args  # disattiverebbe il login dell'abbonamento


def test_private_workdir_removed_on_error(fake: FakeRun) -> None:
    fake.exc = subprocess.TimeoutExpired(["claude"], 1)
    with pytest.raises(ProviderError):
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="")
    assert not os.path.exists(fake.calls[0]["cwd"])


class FakePopen:
    """Processo finto che non finisce mai in tempo: al primo `communicate` scade, al secondo esce."""

    instances: list[FakePopen] = []

    def __init__(self, argv: list[str], **kwargs: Any) -> None:
        self.argv, self.kwargs, self.pid, self.waits = argv, kwargs, 4242, []
        self.killed = False
        FakePopen.instances.append(self)

    def communicate(self, stdin: str | None = None, timeout: float | None = None) -> tuple[str, str]:
        self.waits.append(timeout)
        if len(self.waits) == 1:
            raise subprocess.TimeoutExpired(self.argv, timeout or 0)
        return "", ""

    def kill(self) -> None:
        self.killed = True


@pytest.mark.parametrize("windows", [True, False])
def test_timeout_kills_whole_process_tree(monkeypatch: pytest.MonkeyPatch, windows: bool) -> None:
    FakePopen.instances = []
    killed: list[Any] = []
    monkeypatch.setattr(claude_cli, "WINDOWS", windows)
    monkeypatch.setattr(claude_cli.subprocess, "Popen", FakePopen)
    monkeypatch.setattr(claude_cli.subprocess, "run", lambda args, **kw: killed.append(args))
    monkeypatch.setattr(claude_cli.os, "killpg", lambda pid, sig: killed.append(("killpg", pid)), raising=False)
    with pytest.raises(subprocess.TimeoutExpired):
        claude_cli._execute(["claude.CMD", "-p"], "testo", 1, tempfile.gettempdir())
    proc = FakePopen.instances[0]
    assert proc.kwargs["shell"] is False
    if windows:
        assert killed == [["taskkill", "/T", "/F", "/PID", "4242"]]
        assert "creationflags" in proc.kwargs
    else:
        assert killed == [("killpg", 4242)]
        assert proc.kwargs["start_new_session"] is True
    assert proc.waits == [1, claude_cli.KILL_WAIT_S]  # poi solo un'attesa breve, mai bloccata


def test_complete_runs_binary_without_shell_and_prompt_on_stdin(fake: FakeRun) -> None:
    out = ClaudeCliProvider().complete([{"role": "user", "content": "testo finto"}], model="sonnet",
                                       system="Sei un assistente.")
    call = fake.calls[0]
    assert call["args"][0] == "/finto/bin/claude"
    assert call["args"][1:4] == ["-p", "--output-format", "json"]
    assert call["args"][call["args"].index("--model") + 1] == "sonnet"
    assert call["args"][call["args"].index("--tools") + 1] == ""  # nessuno strumento
    assert not call.get("shell")
    assert call["timeout"] > 0
    assert "testo finto" in call["input"] and "Sei un assistente." in call["input"]
    assert all("testo finto" not in a for a in call["args"])  # il prompt non va negli argomenti
    assert out.text == '{"risposta": "ciao"}'
    assert (out.usage.input_tokens, out.usage.output_tokens) == (15, 7)


def test_cost_is_zero_for_subscription_models() -> None:
    from searchjob.ai import runner

    assert claude_cli.models()  # i modelli dell'abbonamento sono nel catalogo
    assert all(runner._cost(m, 1000, 1000) == 0 for m in claude_cli.models())


def test_env_never_forwards_credentials(fake: FakeRun, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-finta")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "token-finto")
    monkeypatch.setenv("SECRET_KEY", "segreto-finto")
    ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="")
    env = fake.calls[0]["env"]
    assert "sk-ant-finta" not in env.values() and "token-finto" not in env.values()
    assert "segreto-finto" not in env.values()
    assert "--model" not in fake.calls[0]["args"]  # modello vuoto: quello predefinito di Claude Code


def test_missing_binary_gives_italian_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(claude_cli.shutil, "which", lambda name: None)
    called = FakeRun()
    monkeypatch.setattr(claude_cli, "_execute", called)
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="sonnet")
    assert exc.value.kind == "unavailable"
    assert "Claude Code non trovato" in str(exc.value)
    assert not called.calls


def test_invalid_json_is_bad_request(fake: FakeRun) -> None:
    fake.stdout = "non json"
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="sonnet")
    assert exc.value.kind == "bad_request"
    assert "non json" not in str(exc.value)


def test_timeout_is_unavailable(fake: FakeRun) -> None:
    fake.exc = subprocess.TimeoutExpired(["claude"], 1)
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="sonnet")
    assert exc.value.kind == "unavailable" and "in tempo" in str(exc.value)


def test_not_logged_in_is_auth_without_raw_output(fake: FakeRun) -> None:
    fake.stdout = json.dumps({"is_error": True, "result": "Invalid API key · Please run /login sk-ant-x"})
    fake.returncode = 1
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="sonnet")
    assert exc.value.kind == "auth"
    assert "esegui `claude`" in str(exc.value) and "sk-ant" not in str(exc.value)


def test_usage_limit_is_rate_limit(fake: FakeRun) -> None:
    fake.stdout = json.dumps({"is_error": True, "result": "Claude AI usage limit reached"})
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="sonnet")
    assert exc.value.kind == "rate_limit"


def test_empty_fields_do_not_break(fake: FakeRun) -> None:
    fake.stdout = json.dumps({"is_error": False, "result": "", "usage": {}})
    out = ClaudeCliProvider().complete([{"role": "user", "content": ""}], model="", system=None)
    assert out.text == "" and out.usage.input_tokens == 0 and out.usage.output_tokens == 0


def test_bad_model_name_never_reaches_args(fake: FakeRun) -> None:
    with pytest.raises(ProviderError):
        ClaudeCliProvider().complete([{"role": "user", "content": "x"}], model="sonnet & calc")
    assert not fake.calls


def test_list_models_only_asks_version(fake: FakeRun) -> None:
    fake.stdout = "2.5.0 (Claude Code)"
    assert ClaudeCliProvider().list_models() == claude_cli.models()
    assert fake.calls[0]["args"][1:] == ["--version"]
    assert fake.calls[0]["input"] is None


def test_verify_adds_one_minimal_call(fake: FakeRun) -> None:
    assert ClaudeCliProvider().verify() == claude_cli.models()
    assert [c["args"][1] for c in fake.calls] == ["--version", "-p"]
