"""Avvisi del sistema operativo (spec funzioni prima del collaudo §2.5, T5): Windows con PowerShell e le API di
sistema già installate, macOS con `osascript`, Linux con `notify-send`. Se il comando non c'è, `False` e resta l'avviso
in app. Nessun server esterno.

Sicurezza: titolo e testo sono testo esterno non fidato (il titolo di un annuncio) e non entrano mai nello script,
che è una costante. Passano come variabili d'ambiente (PowerShell) o come argomenti in lista senza shell (osascript
con `on run argv`, notify-send dopo `--`), dopo aver tolto i caratteri di controllo e tagliato la lunghezza."""

import base64
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from collections import deque
from urllib.parse import urlsplit

from searchjob.core.config import settings

log = logging.getLogger("searchjob")

TITLE_MAX, BODY_MAX = 80, 200
TITLE_VAR, BODY_VAR, LINK_VAR = "SEARCHJOB_AVVISO_TITOLO", "SEARCHJOB_AVVISO_TESTO", "SEARCHJOB_AVVISO_LINK"
LINK_MAX = 300
_LOCAL_PATH = re.compile(r"/(?!/)[A-Za-z0-9/_.\-?=&#]*")  # percorso dell'app: niente schema, host, spazi o virgolette
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
TIMEOUT = 20
BURST, BURST_WINDOW = 3, 60.0  # al massimo 3 avvisi al minuto: gli altri restano nella campanella
# solo ciò che serve a mostrare un avviso: mai chiavi o token dell'app (regola 126)
ENV_ALLOWED = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "USERNAME",
               "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS",
               "XDG_RUNTIME_DIR")

# Script costante: il testo arriva da $env, CreateTextNode lo tratta come testo (mai come XML)
POWERSHELL_SCRIPT = (
    "$ErrorActionPreference = 'Stop'; "
    "[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
    "ContentType = WindowsRuntime]; "
    "$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
    "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
    "$text = $xml.GetElementsByTagName('text'); "
    f"[void]$text.Item(0).AppendChild($xml.CreateTextNode($env:{TITLE_VAR})); "
    f"[void]$text.Item(1).AppendChild($xml.CreateTextNode($env:{BODY_VAR})); "
    "$binding = $xml.GetElementsByTagName('binding').Item(0); "
    "$binding.SetAttribute('template', 'ToastGeneric'); "
    "$sign = $xml.CreateElement('text'); "
    "$sign.SetAttribute('placement', 'attribution'); "
    "[void]$sign.AppendChild($xml.CreateTextNode('SearchJob')); "
    "[void]$binding.AppendChild($sign); "
    f"if ($env:{LINK_VAR}) {{ "
    "$xml.DocumentElement.SetAttribute('activationType', 'protocol'); "
    f"$xml.DocumentElement.SetAttribute('launch', $env:{LINK_VAR}) }}; "
    "$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe'; "
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show("
    "[Windows.UI.Notifications.ToastNotification]::new($xml))"
)
_POWERSHELL_ARGS = ("-NoProfile", "-NonInteractive", "-EncodedCommand",
                    base64.b64encode(POWERSHELL_SCRIPT.encode("utf-16-le")).decode("ascii"))
_OSASCRIPT_ARGS = ("-e", "on run argv", "-e", "display notification (item 2 of argv) with title (item 1 of argv) subtitle \"SearchJob\"",
                   "-e", "end run")
PLATFORM = sys.platform
_DROPPED = {"Cc", "Cf", "Cs"}  # controllo, formato (es. inversione del verso), surrogati

_recent: deque[float] = deque()
_shown: deque[str] = deque(maxlen=500)  # notifiche già mostrate dal sistema: il browser non le ripete
_lock = threading.Lock()


def local_url(link: str | None) -> str | None:
    """Indirizzo dell'app su questo PC per il clic sul toast; `None` se il link non è un percorso dell'app."""
    if not link or len(link) > LINK_MAX or not _LOCAL_PATH.fullmatch(link):
        return None
    base = urlsplit(settings.FRONTEND_HOST)
    if base.scheme not in ("http", "https") or base.hostname not in _LOCAL_HOSTS or base.username:
        return None
    return settings.FRONTEND_HOST.rstrip("/") + link


def mark_shown(note_id: object) -> None:
    _shown.append(str(note_id))


def was_shown(note_id: object) -> bool:
    return str(note_id) in _shown


def clean(text: str, limit: int) -> str:
    """Caratteri di controllo tolti, spazi uniti, lunghezza tagliata; mai un «-» in testa (opzioni di getopt)."""
    kept = "".join(" " if unicodedata.category(ch) in _DROPPED else ch for ch in text or "")
    out = " ".join(kept.split())[:limit]
    return f" {out[: limit - 1]}" if out.startswith("-") else out


def _env() -> dict[str, str]:
    return {k: v for k in ENV_ALLOWED if (v := os.environ.get(k)) is not None}


def command(platform: str, title: str, body: str, url: str | None = None) -> tuple[list[str], dict[str, str]] | None:
    """Comando e ambiente per il sistema; `None` se il sistema non è previsto o il programma non c'è. Il clic che
    apre `url` c'è solo su Windows (osascript e notify-send senza attesa non lo gestiscono)."""
    env = _env()
    if platform == "win32":
        exe = shutil.which("powershell.exe") or shutil.which("powershell")
        texts = {TITLE_VAR: title, BODY_VAR: body, **({LINK_VAR: url} if url else {})}
        return ([exe, *_POWERSHELL_ARGS], {**env, **texts}) if exe else None
    if platform == "darwin":
        exe = shutil.which("osascript")
        return ([exe, *_OSASCRIPT_ARGS, title, body], env) if exe else None
    if platform.startswith("linux") or "bsd" in platform:
        exe = shutil.which("notify-send")
        return ([exe, "--app-name=SearchJob", "--", title, body], env) if exe else None
    return None


def _run(argv: list[str], env: dict[str, str]) -> None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # su Windows nessuna finestra della console
    try:
        subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,  # noqa: S603 - lista
                       stderr=subprocess.DEVNULL, timeout=TIMEOUT, check=False, creationflags=flags)
    except (OSError, subprocess.SubprocessError) as exc:
        log.info("Avviso di sistema non mostrato: %s", type(exc).__name__)


def _launch(argv: list[str], env: dict[str, str]) -> None:
    """In un thread a parte: chi chiama `notify` (una richiesta, il worker) non aspetta PowerShell."""
    threading.Thread(target=_run, args=(argv, env), daemon=True, name="avviso-sistema").start()


def _allowed(priority: bool) -> bool:
    now = time.monotonic()
    with _lock:
        while _recent and now - _recent[0] > BURST_WINDOW:
            _recent.popleft()
        if len(_recent) >= BURST and not priority:
            return False
        _recent.append(now)
        return True


def show(title: str, body: str = "", *, link: str | None = None, priority: bool = False,
         platform: str | None = None) -> bool:
    """Un avviso del sistema operativo; `False` (mai un errore) se spento, senza programma o oltre il tetto.
    `priority` (colloqui e scadenze) passa il tetto al minuto; `link` vale solo se è un percorso dell'app."""
    if not settings.SYSTEM_NOTICES:
        return False
    built = command(platform or PLATFORM, clean(title, TITLE_MAX), clean(body, BODY_MAX), local_url(link))
    if built is None or not _allowed(priority):
        return False
    try:
        _launch(*built)
    except Exception:  # noqa: BLE001 - un avviso mancato non rompe mai chi lo chiede
        log.info("Avviso di sistema non avviato", exc_info=True)
        return False
    return True
