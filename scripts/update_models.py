# ruff: noqa: T201  (script a riga di comando: stampa il confronto)
"""Aggiorna `catalog/models.yaml` con models.dev (MIT, https://models.dev/api.json).

Per ogni modello del catalogo cerca la stessa voce presso lo stesso fornitore (mai un rivenditore con altri prezzi)
e confronta visione, strumenti, contesto e prezzi. models.dev dà i prezzi in $ per milione di token: si convertono in
€ con il cambio di riferimento della BCE del giorno. `quality` resta una scelta a mano; i modelli nuovi si elencano.
Uso: `uv run --project backend python scripts/update_models.py [--write] [api.json già scaricato]`.
"""

import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog" / "models.yaml"
URL = "https://models.dev/api.json"
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
PROVIDERS = {"anthropic": "anthropic", "openai": "openai", "gemini": "google", "deepseek": "deepseek",
             "mistral": "mistral", "openrouter": "openrouter"}  # claude (abbonamento) e ollama: non si toccano
UA = {"User-Agent": "SearchJob/1.0 (uso personale)"}


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as resp:  # noqa: S310 - URL fissi
        return resp.read()


def usd_per_eur() -> tuple[float, str]:
    text = _get(ECB).decode("utf-8")
    rate = re.search(r"currency='USD' rate='([0-9.]+)'", text)
    day = re.search(r"time='([0-9-]+)'", text)
    if not rate:
        raise SystemExit("Cambio BCE non trovato")
    return float(rate.group(1)), day.group(1) if day else date.today().isoformat()


def changes(ours: dict, theirs: dict, rate: float) -> dict[str, object]:
    out: dict[str, object] = {}
    vision = "image" in ((theirs.get("modalities") or {}).get("input") or [])
    context = (theirs.get("limit") or {}).get("context")
    cost = theirs.get("cost") or {}
    wanted = {"vision": vision, "tool_use": bool(theirs.get("tool_call")), "context": context}
    if cost.get("input") and cost.get("output"):  # un prezzo 0 di models.dev non sostituisce mai un prezzo vero
        wanted |= {"price_in": round(cost["input"] / rate, 3), "price_out": round(cost["output"] / rate, 3)}
    for key, value in wanted.items():
        if value is not None and ours.get(key) != value:
            out[key] = value
    return out


def _write(text: str, model_id: str, new: dict[str, object]) -> str:
    start = text.index(f"- {{id: {model_id},")
    end = text.find("\n  - {", start)
    end = len(text) if end < 0 else end
    block = text[start:end]
    for key, value in new.items():
        shown = str(value).lower() if isinstance(value, bool) else (f"{value:g}" if isinstance(value, float) else str(value))
        block = re.sub(rf"\b{key}: [^,}}]+", f"{key}: {shown}", block, count=1)
    return text[:start] + block + text[end:]


def main(argv: list[str]) -> int:
    write = "--write" in argv
    files = [a for a in argv[1:] if not a.startswith("--")]
    data = json.loads(Path(files[0]).read_text(encoding="utf-8") if files else _get(URL).decode("utf-8"))
    rate, day = usd_per_eur()
    text = CATALOG.read_text(encoding="utf-8")
    catalog = yaml.safe_load(text)["models"]
    print(f"Cambio BCE del {day}: 1 € = {rate} $")
    for m in catalog:
        provider = PROVIDERS.get(m["provider"])
        theirs = ((data.get(provider) or {}).get("models") or {}).get(m["id"]) if provider else None
        if theirs is None:
            print(f"{m['id']}: non confrontato ({'fornitore escluso' if not provider else 'non presente su models.dev'})")
            continue
        if new := changes(m, theirs, rate):
            print(f"{m['id']}: " + "; ".join(f"{k}: {m.get(k)} -> {v}" for k, v in new.items()))
            if write:
                text = _write(text, m["id"], new)
    if write:
        text = re.sub(r"# vanno verificati e aggiornati quando cambiano i listini dei provider\)\.",
                      f"# aggiornati da models.dev il {date.today().isoformat()}, cambio BCE {rate} $/€ del {day}).", text)
        yaml.safe_load(text)  # il file resta YAML valido
        CATALOG.write_text(text, encoding="utf-8")
        print("Catalogo aggiornato.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
