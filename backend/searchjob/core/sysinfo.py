"""Memoria del PC per consigliare la via dell'AI al primo avvio (F41, C33). Solo API di sistema, nessuna dipendenza.

Windows: `GlobalMemoryStatusEx` (ctypes); Linux: `/proc/meminfo`; altrove: non letta. Se la lettura fallisce il
consiglio resta prudente (la chiave in cloud) e lo dice."""

import ctypes
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

GB = 1024**3


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def total_ram_gb() -> float | None:
    """GB di memoria fisica, o `None` se il sistema non la dice."""
    try:
        if sys.platform == "win32":
            status = _MemoryStatus()
            status.dwLength = ctypes.sizeof(_MemoryStatus)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
                return None
            return round(status.ullTotalPhys / GB, 1)
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) * 1024 / GB, 1)
    except (OSError, ValueError, AttributeError):
        return None
    return None


@dataclass
class Advice:
    ram_gb: float | None
    way: Literal["chiave", "piccolo", "locale"]
    text: str


def advice(ram_gb: float | None) -> Advice:
    if ram_gb is None:
        return Advice(None, "chiave", "Non riesco a leggere la memoria del PC: la via più sicura è una chiave "
                                      "di un servizio online. Puoi anche continuare senza AI.")
    if ram_gb < 10:
        return Advice(ram_gb, "chiave", f"Il PC ha {ram_gb:g} GB di memoria: un modello locale sarebbe troppo lento. "
                                        "Consigliata una chiave di un servizio online, oppure continua senza AI.")
    if ram_gb < 16:
        return Advice(ram_gb, "piccolo", f"Il PC ha {ram_gb:g} GB di memoria: va bene un modello locale piccolo per "
                                         "le prove, ma per i testi migliori conviene una chiave online.")
    return Advice(ram_gb, "locale", f"Il PC ha {ram_gb:g} GB di memoria: puoi usare un modello locale, che resta sul "
                                    "tuo PC e non costa nulla.")
