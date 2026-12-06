"""Nessun segreto in chiaro nei testi che escono (log, errori, AiCall, Monitor): decisione D dello spec R0.

`remember` registra il valore di ogni chiave che passa dal livello delle chiavi (`core.vault`); `scrub` lo toglie da
qualunque testo, e toglie anche le forme note (sk-…, AIza…, key=…, Bearer …) per le chiavi che il processo non ha
ancora letto. Solo in memoria: il registro dei valori non si salva mai."""

import re
import threading

MASK = "••••"
_MIN_LEN = 8  # sotto questa lunghezza un valore si confonderebbe con testo normale
_known: set[str] = set()
_snapshot: tuple[str, ...] = ()  # copia immutabile, dal più lungo: scrub non scorre mai il set vivo
_lock = threading.Lock()
_SHAPES = (
    re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\btvly-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{12,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{12,}"),
    re.compile(r"\bxai-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"\bpplx-[A-Za-z0-9_\-]{12,}"),
)
_NAMED = re.compile(r"(?i)((?:api[_-]?key|apikey|access[_-]?token|token|secret|password|key)[\"']?\s*[=:]\s*[\"']?"
                    r"|bearer\s+|basic\s+|authorization:\s*)([^\s&\"',;]{8,})")


def remember(value: str | None) -> None:
    global _snapshot
    if value and len(value) >= _MIN_LEN:
        with _lock:
            if value not in _known:
                _known.add(value)
                _snapshot = tuple(sorted(_known, key=len, reverse=True))


def forget_all() -> None:
    global _snapshot
    with _lock:
        _known.clear()
        _snapshot = ()


def scrub(text: str) -> str:
    for value in _snapshot:
        if value in text:
            text = text.replace(value, MASK)
    for shape in _SHAPES:
        text = shape.sub(MASK, text)
    return _NAMED.sub(lambda m: m.group(1) + MASK, text)
