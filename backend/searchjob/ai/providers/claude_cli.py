"""Provider «abbonamento» Claude: il programma ufficiale `claude -p` con il login fatto dall'utente.

Termini (docs/riuso/2026-11-10-termini-abbonamento.md): si lancia il binario non modificato, senza shell e con
gli argomenti in lista; il testo va su stdin. L'app non legge, non salva e non inoltra credenziali: niente
`~/.claude`, niente variabili `ANTHROPIC_*` o token OAuth (al sottoprocesso passa solo un ambiente minimo).

Con le immagini (decisione del capo, 05/12/2026) il testo va su stdin come una riga `--input-format stream-json`: un
solo messaggio utente con la trascrizione e i blocchi `image` dell'API Messages; il programma chiede allora anche
`--output-format stream-json` e `--verbose` (`claude --help` 2.1.332). Chi può ricevere un'immagine lo decide
`privacy/destination.py`, non questo modulo: l'abbonamento è cloud come gli altri.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
from typing import Any

from searchjob.ai.catalog import load_catalog
from searchjob.ai.providers.anthropic import image_block
from searchjob.ai.providers.base import Completion, ProviderError, Usage, has_images

NAME = "claude_abbonamento"
LOGIN_HINT = "apri un terminale ed esegui `claude`, poi accedi con il tuo abbonamento"
TIMEOUT_S = 300
VERSION_TIMEOUT_S = 15
KILL_WAIT_S = 5
WINDOWS = os.name == "nt"
# Isolamento (opzioni di `claude --help`): niente CLAUDE.md, hook, plugin o comandi dell'utente, nessun server
# MCP (`--tools ""` non li toglie), nessuna sessione salvata. Non `--bare`: disattiva il login dell'abbonamento.
ISOLATION = ["--safe-mode", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--no-session-persistence",
             "--disable-slash-commands"]
# Solo ciò che serve a trovare il programma, la sua configurazione e la rete: mai chiavi o token.
ENV_KEEP = {
    "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "HOME", "USERPROFILE", "HOMEDRIVE",
    "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "TEMP", "TMP", "TMPDIR", "USER",
    "USERNAME", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR",
    "DBUS_SESSION_BUS_ADDRESS", "CLAUDE_CONFIG_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
    "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE",
}
SYSTEM = "Segui le istruzioni contenute nel messaggio e rispondi solo con il testo richiesto."
_MODEL_RE = re.compile(r"^[A-Za-z0-9._\-\[\]]{1,80}$")
_AUTH_HINTS = ("login", "log in", "not logged", "authenticat", "api key", "oauth", "unauthorized", "credential")
_LIMIT_HINTS = ("usage limit", "rate limit", "limit reached", "quota")


def models() -> list[str]:
    return [m.id for m in load_catalog() if m.provider == NAME]


def _env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k.upper() in ENV_KEEP}


def _text(content: Any, images: list[dict[str, Any]]) -> str:
    """Testo di un messaggio; le parti `image_url` diventano «[immagine N]» e il loro blocco `image` va in `images`."""
    if not isinstance(content, list):
        return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    out = []
    for p in content:
        if isinstance(p, dict) and p.get("type") == "image_url":
            images.append(image_block(p))  # solo immagini in linea: le altre si rifiutano prima di avviare il programma
            out.append(f"[immagine {len(images)}]")
        elif isinstance(p, dict) and p.get("type") == "text":
            out.append(str(p.get("text") or ""))
        else:
            out.append(json.dumps(p, ensure_ascii=False))
    return "\n".join(out)


def _transcript(messages: list[dict], system: str | None, images: list[dict[str, Any]]) -> str:
    parts = [f"## Istruzioni\n{system}"] if system else []
    for m in messages:
        who = "Assistente" if m.get("role") == "assistant" else "Utente"
        parts.append(f"## {who}\n{_text(m.get('content') or '', images)}")
    return "\n\n".join(parts)


def _stream_input(transcript: str, images: list[dict[str, Any]]) -> str:
    """Una riga di `--input-format stream-json`: il messaggio utente con la trascrizione e le immagini."""
    message = {"role": "user", "content": [{"type": "text", "text": transcript}, *images]}
    return json.dumps({"type": "user", "message": message}, ensure_ascii=False) + "\n"


def _stream_result(stdout: str) -> str:
    """Di `--output-format stream-json` (una riga JSON per evento) tiene l'ultimo evento «result», con gli stessi
    campi dell'uscita `json`; senza risultato la risposta resta non leggibile."""
    for line in reversed((stdout or "").splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            return line
    return ""


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _error_from(raw: str) -> ProviderError:
    """Messaggio fisso in italiano: l'uscita del programma non si mostra mai (può contenere dati o segreti)."""
    low = raw.lower()
    if any(h in low for h in _AUTH_HINTS):
        return ProviderError("auth", f"Claude Code senza accesso: {LOGIN_HINT}")
    if any(h in low for h in _LIMIT_HINTS):
        return ProviderError("rate_limit", "Limite del tuo abbonamento Claude raggiunto")
    return ProviderError("unavailable", "Claude Code ha restituito un errore")


def _parse(proc: subprocess.CompletedProcess[str], model: str) -> Completion:
    try:
        data = json.loads(proc.stdout or "")
    except ValueError:
        data = None
    if not isinstance(data, dict):
        if proc.returncode:
            raise _error_from(f"{proc.stdout}\n{proc.stderr}")
        raise ProviderError("bad_request", "Risposta di Claude Code non leggibile")
    if data.get("is_error") or proc.returncode:
        raise _error_from(f"{data.get('result') or ''}\n{proc.stderr}")
    text = data.get("result")
    if not isinstance(text, str):
        raise ProviderError("bad_request", "Risposta di Claude Code non leggibile")
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    tokens_in = sum(_int(usage.get(k)) for k in ("input_tokens", "cache_creation_input_tokens",
                                                   "cache_read_input_tokens"))
    return Completion(text, Usage(tokens_in, _int(usage.get("output_tokens"))), model or NAME)


def _kill_tree(proc: subprocess.Popen[str]) -> None:
    """Al timeout chiude tutto l'albero: su Windows `claude.CMD` è `cmd.exe` e `node` tiene aperte le pipe."""
    try:
        if WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True,
                           timeout=KILL_WAIT_S, check=False)
        else:
            killpg = getattr(os, "killpg")  # noqa: B009 — solo POSIX: così mypy dà lo stesso esito su Windows e Linux
            killpg(proc.pid, getattr(signal, "SIGKILL", 9))
    except (OSError, subprocess.SubprocessError):
        proc.kill()


def _execute(argv: list[str], stdin: str | None, timeout: float, cwd: str) -> subprocess.CompletedProcess[str]:
    group: dict[str, Any] = ({"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)} if WINDOWS
                             else {"start_new_session": True})
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                            errors="replace", env=_env(), cwd=cwd, shell=False, **group)
    try:
        out, err = proc.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            proc.communicate(timeout=KILL_WAIT_S)
        except subprocess.TimeoutExpired:
            pass  # pipe ancora aperte: si rinuncia, l'errore arriva comunque
        raise
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)


class ClaudeCliProvider:
    name = NAME
    is_local = False
    accepts_images = True  # con stream-json (prova reale del 05/12/2026: haiku ha letto un'immagine finta)

    def __init__(self, timeout: float = TIMEOUT_S) -> None:
        self._timeout = timeout

    def _run(self, args: list[str], stdin: str | None, timeout: float) -> subprocess.CompletedProcess[str]:
        binary = shutil.which("claude")
        if not binary:
            raise ProviderError("unavailable", f"Programma Claude Code non trovato: installalo, poi {LOGIN_HINT}")
        workdir = tempfile.mkdtemp(prefix="searchjob-claude-")  # privata (0700): niente `/tmp/.claude` condiviso
        try:
            return _execute([binary, *args], stdin, timeout, workdir)
        except subprocess.TimeoutExpired:
            raise ProviderError("unavailable", "Claude Code non ha risposto in tempo") from None
        except OSError:
            raise ProviderError("unavailable", "Impossibile avviare Claude Code") from None
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def complete(
        self, messages: list[dict], *, model: str, system: str | None = None,
        json_schema: dict | None = None, max_tokens: int = 4096,
    ) -> Completion:
        images: list[dict[str, Any]] = []
        transcript = _transcript(messages, system, images)
        stream = has_images(messages)
        output = ["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"] if stream \
            else ["--output-format", "json"]
        args = ["-p", *output, "--tools", "", *ISOLATION, "--system-prompt", SYSTEM]
        if model:
            if not _MODEL_RE.match(model):
                raise ProviderError("bad_request", "Nome del modello non valido")
            args += ["--model", model]
        if not stream:
            return _parse(self._run(args, transcript, self._timeout), model)
        proc = self._run(args, _stream_input(transcript, images), self._timeout)
        if proc.returncode and not _stream_result(proc.stdout):  # la causa sta in un altro evento: solo per classificare
            raise _error_from(f"{proc.stdout}\n{proc.stderr}")
        return _parse(subprocess.CompletedProcess(proc.args, proc.returncode, _stream_result(proc.stdout),
                                                  proc.stderr), model)

    def list_models(self) -> list[str]:
        """Solo `claude --version`: nessun testo inviato, nessun consumo dell'abbonamento."""
        if self._run(["--version"], None, VERSION_TIMEOUT_S).returncode != 0:
            raise ProviderError("unavailable", "Claude Code non risponde a `claude --version`")
        return models()

    def verify(self) -> list[str]:
        """«Verifica» (solo su richiesta dell'utente): versione più una chiamata minima che prova il login."""
        found = self.list_models()
        self.complete([{"role": "user", "content": "Rispondi solo: ok"}], model=found[-1] if found else "")
        return found
