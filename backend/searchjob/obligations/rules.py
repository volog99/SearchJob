"""Scadenze degli obblighi dal file `data/obblighi.yaml` (spec Obblighi §2): le regole si cambiano nel file."""

from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel

from searchjob.profiles.preferences import Support

__all__ = ["ObligationDue", "Support", "load_rules", "schedule"]

RULES = Path(__file__).resolve().parent / "data" / "obblighi.yaml"
Done = set[tuple[str, str, date]]  # (sostegno, chiave, scadenza) segnati «fatto»


class ObligationDue(BaseModel):
    kind: str  # naspi | adi
    key: str
    title: str
    due_on: date
    where: str
    source: str
    uncertain: bool = False
    state: Literal["da_fare", "fatto", "in_ritardo"]


@lru_cache
def load_rules() -> dict[str, list[dict[str, Any]]]:
    return yaml.safe_load(RULES.read_text(encoding="utf-8")) or {}


def _dates(rule: dict[str, Any], start: date, today: date) -> list[date]:
    first = start + timedelta(days=int(rule["giorni"]))
    every = rule.get("ogni_giorni")
    if not every:
        return [first]
    out = [first]
    while out[-1] < today:  # le scadenze passate e la prossima
        out.append(out[-1] + timedelta(days=int(every)))
    return out[-2:]  # l'ultima passata (fatta o in ritardo) e la prossima


def schedule(supports: list[Support], done: Done, today: date) -> list[ObligationDue]:
    """Scadenze dei sostegni attivi. Senza data di partenza un obbligo non compare; un sostegno finito non ne ha."""
    out: list[ObligationDue] = []
    for s in supports:
        if s.fine and s.fine < today:
            continue
        for rule in load_rules().get(s.kind, []):
            start = getattr(s, rule["da"], None)
            if start is None or rule.get("giorni") is None or (rule.get("salvo") and getattr(s, rule["salvo"], None)):
                continue
            for due in _dates(rule, start, today):
                state = ("fatto" if (s.kind, rule["chiave"], due) in done
                         else "in_ritardo" if due < today else "da_fare")
                out.append(ObligationDue(kind=s.kind, key=rule["chiave"], title=rule["titolo"], due_on=due,
                                         where=rule["dove"], source=rule["fonte"], uncertain=bool(rule.get("incerto")),
                                         state=state))
    return sorted(out, key=lambda d: d.due_on)
