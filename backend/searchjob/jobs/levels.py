"""Criteri e affidabilità a 4 livelli (spec ridisegno §3.3): Non conta · Poco · Conta · Molto.

Il livello (0-3) è ciò che l'utente sceglie, i punti li calcola SearchJob da questa tabella.
Adattato da docs/design/prototipo/index.src.html (`LVV`). Il collegamento al punteggio è in R9 (F3-F6).
"""
from typing import Any

LEVEL_NAMES = ("Non conta", "Poco", "Conta", "Molto")

# punti dei 4 livelli per criterio (w.* = criteri del punteggio, a.* = annunci poco affidabili);
# w.req è il tetto al punteggio con un requisito obbligatorio mancante: 100 = nessun tetto
POINTS: dict[str, tuple[int, int, int, int]] = {
    "w.ct": (0, 3, 5, 10), "w.mode": (0, 5, 10, 20), "w.lv": (0, 5, 10, 20), "w.tu": (0, 3, 5, 10),
    "w.tux": (0, 5, 10, 20), "w.km": (0, 6, 12, 20), "w.pay": (0, 5, 10, 20), "w.req": (100, 70, 50, 30),
    "w.fresh": (0, 2, 4, 8), "w.ben": (0, 2, 4, 8), "w.plus": (0, 3, 5, 10), "w.exp": (0, 5, 10, 20),
    "w.agz": (0, 3, 6, 12), "w.ora": (0, 5, 10, 20),
    "a.old": (0, 5, 10, 20), "a.rep": (0, 3, 5, 10), "a.min": (0, 8, 15, 25), "a.gone": (0, 8, 15, 25),
    "a.city": (0, 3, 5, 10), "a.due": (0, 1, 2, 5), "a.ld": (0, 2, 3, 6), "a.nopay": (0, 2, 4, 8),
    "a.vague": (0, 3, 5, 10), "a.mail": (0, 2, 4, 8),
}
CRITERIA_KEYS = tuple(k for k in POINTS if k.startswith("w."))
RELIABILITY_KEYS = tuple(k for k in POINTS if k.startswith("a."))

# livello di serie. Quelli che esistono già oggi sono i più vicini ai pesi attuali (`soft_adjustment`,
# `AppSettings.*_malus`); «Distanza» è «Molto» (oggi −20), non «Conta» come nel prototipo (−12)
_DEFAULT_CRITERIA = {"w.ct": 2, "w.mode": 2, "w.lv": 1, "w.tu": 2, "w.tux": 2, "w.km": 3, "w.pay": 2, "w.req": 2,
                     "w.fresh": 2, "w.ben": 2, "w.plus": 2, "w.exp": 2, "w.agz": 1, "w.ora": 2}
_DEFAULT_RELIABILITY = {"a.old": 2, "a.rep": 2, "a.min": 2, "a.gone": 2, "a.city": 2, "a.due": 2, "a.ld": 2,
                        "a.nopay": 1, "a.vague": 1, "a.mail": 1}

# peso che hanno oggi i criteri già esistenti (il più grande dei due versi), per la prova dei predefiniti
TODAY: dict[str, int] = {"w.ct": 10, "w.tu": 5, "w.pay": 15, "w.km": 20, "w.req": 50, "a.old": 10, "a.rep": 5,
                         "a.min": 15, "a.gone": 15, "a.city": 5, "a.due": 2, "a.ld": 3}


def default_criteria_levels() -> dict[str, int]:
    return dict(_DEFAULT_CRITERIA)


def default_reliability_levels() -> dict[str, int]:
    return dict(_DEFAULT_RELIABILITY)


def points(key: str, level: int) -> int:
    return POINTS[key][level]


def check_levels(value: dict[str, Any] | None, keys: tuple[str, ...]) -> dict[str, int] | None:
    """Solo criteri conosciuti e livelli da 0 a 3 (altrimenti ValueError con testo per l'utente)."""
    if value is None:
        return None
    unknown = set(value) - set(keys)
    if unknown:
        raise ValueError(f"Criteri sconosciuti: {', '.join(sorted(unknown))}")
    for key, level in value.items():
        if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 3:
            raise ValueError(f"Livello non valido per «{key}»: serve un numero da 0 a 3")
    return value


# affidabilità: criterio → campo di `AppSettings` che oggi porta lo stesso peso
RELIABILITY_FIELDS = {"a.old": "stale_malus", "a.rep": "repost_malus", "a.min": "minimi_malus",
                      "a.gone": "ghost_gone_malus", "a.city": "ghost_multicity_malus",
                      "a.due": "ghost_no_deadline_malus", "a.ld": "ghost_unstructured_malus"}


def reliability_view(cfg: Any, levels: dict[str, int] | None) -> Any:
    """Copia delle impostazioni con i pesi dell'affidabilità decisi dai livelli (F6). Un livello ancora quello di
    serie lascia il valore salvato (chi aveva personalizzato un peso non lo perde); uno cambiato vale i suoi punti.
    Senza livelli, `cfg` così com'è."""
    if not levels:
        return cfg
    from types import SimpleNamespace

    base = default_reliability_levels()
    values = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(vars(cfg))
    for key, field in RELIABILITY_FIELDS.items():
        level = levels.get(key, base[key])
        if level != base[key]:
            values[field] = points(key, level)
    return SimpleNamespace(**values)


def requirement_cap(cfg: Any, levels: dict[str, int] | None) -> int:
    """Tetto al punteggio con un requisito obbligatorio mancante: il livello, se non è quello di serie."""
    level = (levels or {}).get("w.req", _DEFAULT_CRITERIA["w.req"])
    return int(cfg.requirement_cap) if level == _DEFAULT_CRITERIA["w.req"] else points("w.req", level)
