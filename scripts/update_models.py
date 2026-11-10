# ruff: noqa: T201  (script a riga di comando: stampa il confronto)
"""Confronta `catalog/models.yaml` con models.dev (MIT, https://models.dev/api.json) e stampa le differenze.

Non scrive nulla: il catalogo ha commenti e voci scelte a mano (`quality`), quindi le correzioni si fanno a mano.
Uso: `uv run --project backend python scripts/update_models.py [file-json-già-scaricato]`.
Prezzi di models.dev in $ per milione di token: confrontati con i nostri € solo come ordine di grandezza.
"""

import json
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
URL = "https://models.dev/api.json"


def load_remote(path: str | None) -> dict[str, dict]:
    if path:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "SearchJob/1.0 (uso personale)"})
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - URL fisso https
            data = json.loads(resp.read().decode("utf-8"))
    models: dict[str, dict] = {}
    for provider in data.values():
        for mid, m in (provider.get("models") or {}).items():
            models.setdefault(mid, m)
    return models


def differences(ours: dict, theirs: dict) -> list[str]:
    out = []
    vision = "image" in ((theirs.get("modalities") or {}).get("input") or [])
    pairs = [("vision", ours.get("vision", False), vision), ("tool_use", ours.get("tool_use", False),
             bool(theirs.get("tool_call"))), ("context", ours.get("context"), (theirs.get("limit") or {}).get("context"))]
    cost = theirs.get("cost") or {}
    pairs += [("price_in", ours.get("price_in"), cost.get("input")), ("price_out", ours.get("price_out"), cost.get("output"))]
    for name, mine, other in pairs:
        if other is not None and mine != other:
            out.append(f"{name}: {mine} → {other}")
    return out


def main(argv: list[str]) -> int:
    catalog = yaml.safe_load((ROOT / "catalog" / "models.yaml").read_text(encoding="utf-8"))["models"]
    remote = load_remote(argv[1] if len(argv) > 1 else None)
    ours = {m["id"] for m in catalog}
    for m in catalog:
        theirs = remote.get(m["id"])
        if theirs is None:
            print(f"{m['id']}: non presente su models.dev")
        elif diff := differences(m, theirs):
            print(f"{m['id']}: " + "; ".join(diff))
    news = sorted(mid for mid in remote if mid not in ours and any(p in mid for p in ("claude", "gpt-", "gemini")))
    print(f"\nModelli su models.dev non nel catalogo (prime 30 di {len(news)}): " + ", ".join(news[:30]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
