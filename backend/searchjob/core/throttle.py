"""Freno sui tentativi falliti: dopo ogni errore l'attesa raddoppia (1, 2, 4… secondi) fino a un tetto.

Lo stato è in memoria: basta contro la forza bruta su un'app che gira su un solo processo, e un riavvio lo azzera.
"""

import time


def _now() -> float:
    return time.monotonic()


class Attempts:
    def __init__(self, base: float = 1.0, cap: float = 60.0) -> None:
        self.base, self.cap = base, cap
        self._state: dict[str, tuple[int, float]] = {}  # chiave → (errori di fila, fine dell'attesa)

    def wait(self, key: str) -> float:
        """Secondi che mancano prima del prossimo tentativo (0 = si può provare)."""
        return max(0.0, self._state.get(key, (0, 0.0))[1] - _now())

    def fail(self, key: str) -> None:
        count = self._state.get(key, (0, 0.0))[0] + 1
        self._state[key] = (count, _now() + min(self.cap, self.base * 2 ** (count - 1)))

    def ok(self, key: str) -> None:
        self._state.pop(key, None)

    def clear(self) -> None:
        self._state.clear()


unlock_attempts = Attempts()  # sblocco della cassaforte, per utente
