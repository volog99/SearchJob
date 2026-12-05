"""Blocco del registro tra processi (due server sullo stesso registro): file `<registro>/.lock` a parte.

Sola libreria standard: `msvcrt.locking` su Windows, `fcntl.flock` altrove. Ogni `hold` apre il file da capo,
quindi esclude anche un altro thread dello stesso processo. Attesa massima `WAIT_SECONDS`, poi `RegistryBusy`
(503 «registro occupato» dalla rotta). Le letture non lo prendono: si scrive solo in aggiunta, righe intere.
"""

import contextlib
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path

LOCK_NAME = ".lock"
WAIT_SECONDS = 5.0
RETRY_SECONDS = 0.02


class RegistryBusy(Exception):
    def __init__(self) -> None:
        super().__init__("Registro del collaudo occupato da un'altra scrittura: riprova tra poco")


if sys.platform == "win32":
    import msvcrt

    def _try_lock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)  # OSError se lo tiene un altro handle

    def _unlock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _try_lock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)  # OSError (EWOULDBLOCK) se lo tiene un altro

    def _unlock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextlib.contextmanager
def hold(registry: Path) -> Iterator[None]:
    """Tiene il blocco del registro per il blocco `with`; `RegistryBusy` dopo `WAIT_SECONDS` di attesa."""
    fd = os.open(registry / LOCK_NAME, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while True:
            try:
                _try_lock(fd)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RegistryBusy() from None
                time.sleep(RETRY_SECONDS)
        try:
            yield
        finally:
            _unlock(fd)
    finally:
        os.close(fd)
