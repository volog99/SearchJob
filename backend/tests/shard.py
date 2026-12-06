"""Divide la suite in parti per la CI (`PYTEST_PARTE=i/n`): i file restano interi (come `--dist loadfile`) e vanno,
dal più pesante, alla parte con meno test: ogni test sta in una sola parte, senza buchi né doppioni."""

import os
from collections import Counter


def parse(value: str) -> tuple[int, int]:
    """«2/3» -> (2, 3); un valore storto è un errore chiaro, non una suite per metà."""
    try:
        i, n = (int(x) for x in value.split("/"))
    except ValueError as exc:
        raise ValueError(f"PYTEST_PARTE deve essere del tipo 2/3, trovato {value!r}") from exc
    if not 1 <= i <= n:
        raise ValueError(f"PYTEST_PARTE fuori intervallo: {value!r}")
    return i, n


def assign(files: list[str], i: int, n: int) -> set[str]:
    """I file della parte i di n; `files` ha un elemento per test (il file a cui appartiene)."""
    counts = Counter(files)
    load = [0] * n
    mine: set[str] = set()
    for name, size in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        k = load.index(min(load))
        load[k] += size
        if k == i - 1:
            mine.add(name)
    return mine


def select(items: list, value: str | None = None) -> tuple[list, list]:  # type: ignore[type-arg]
    """(da eseguire, da escludere); senza `PYTEST_PARTE` tutti."""
    value = value if value is not None else os.environ.get("PYTEST_PARTE", "")
    if not value:
        return items, []
    i, n = parse(value)
    mine = assign([it.nodeid.split("::")[0] for it in items], i, n)
    keep = [it for it in items if it.nodeid.split("::")[0] in mine]
    return keep, [it for it in items if it not in keep]
