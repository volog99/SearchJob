"""Genera data-static/comuni.json (nome, provincia, codice catastale, CAP, lat, lon) dai dati in third_party."""

import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "third_party" / "comuni-italiani"


def key(name: str) -> str:
    s = unicodedata.normalize("NFD", name.lower())
    return "".join(c for c in s if c.isalnum())


comuni = json.loads((SRC / "comuni.json").read_text(encoding="utf-8"))
geo = [g for g in json.loads((SRC / "italy_geo.json").read_text(encoding="utf-8")) if str(g.get("istat", "")).isdigit() and g.get("lat")]
by_istat = {str(int(g["istat"])): g for g in geo}
by_name = {key(g["comune"]): g for g in geo}
out = []
for c in comuni:
    g = by_istat.get(str(int(c["codice"]))) or by_name.get(key(c["nome"]))
    if not g:
        continue
    out.append({"n": c["nome"], "p": c["sigla"], "cc": c["codiceCatastale"], "cap": c["cap"][:1],
                "lat": round(float(g["lat"]), 4), "lon": round(float(g["lng"]), 4)})
(ROOT / "data-static" / "comuni.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print(f"{len(out)}/{len(comuni)} comuni con coordinate")
