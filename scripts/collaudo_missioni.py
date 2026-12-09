#!/usr/bin/env python3
# Adattato da scripts/collaudo_voci.py (questo progetto; nessuna licenza esterna)
"""Genera le missioni del collaudo (`docs/collaudo/missioni.json`) dalla guida del capo.

Il testo si scrive solo nella guida (`docs/prove/collaudo-capo.md`); il json si rigenera e si committa. Se qualcosa
nelle missioni non si riconosce, lo script si ferma con riga e motivo: nulla si perde in silenzio.
Uso: py -3 -I scripts/collaudo_missioni.py [--da <guida.md>] [--a <missioni.json>]   (Linux: python3 -I)
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, TextIO

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "prove" / "collaudo-capo.md"
MISSIONS = ROOT / "docs" / "collaudo" / "missioni.json"

MISSION_ID = re.compile(r"M\d{2,3}")
MISSION_TITLE = re.compile(r"## Missione \d+ — (.+)")
STEP_TITLE = re.compile(r"### Passo \d+ — (\S+)")
MISSION_FIELD = re.compile(r"\*\*([^*]+):\*\*(.*)")
STEP_FIELD = re.compile(r"- \*\*([^*]+):\*\*(.*)")

MISSION_KEYS = {"Id": "id", "Obiettivo": "obiettivo", "Chi la fa": "chi", "Descrizione": "descrizione",
                "Voci": "voci", "Risposta attesa finale": "atteso", "Cosa non si annulla": "non_si_annulla",
                "Quando chiamare Carlo": "chiama_carlo"}
STEP_KEYS = {"Cosa fare": "fare", "Cosa deve succedere": "atteso", "Monitor": "monitor",
             "Non si annulla": "non_si_annulla", "Fermati e chiama Carlo": "fermati", "Chi": "chi"}
WHO = {"": [], "capo": ["capo"], "Carlo": ["carlo"], "capo e Carlo": ["capo", "carlo"]}

# Per ogni missione: i campi letti con la loro riga, il titolo e i passi.
Fields = dict[str, tuple[int, str]]


class GuideError(Exception):
    """La guida non si può leggere: il messaggio dice riga e motivo."""

    def __init__(self, line: int, reason: str) -> None:
        super().__init__(f"riga {line}: {reason}")


def say(text: str, stream: TextIO | None = None) -> None:
    (stream or sys.stdout).write(text + "\n")


def _blocks(text: str) -> tuple[set[str], list[dict[str, Any]]]:
    """Divide la guida in missioni e passi; prima della prima missione conta solo `**Id ritirati:**`."""
    retired: set[str] = set()
    missions: list[dict[str, Any]] = []
    retired_seen = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if title := MISSION_TITLE.fullmatch(line):
            missions.append({"line": n, "titolo": title[1].strip(), "fields": {}, "steps": []})
            continue
        field = MISSION_FIELD.fullmatch(line)
        if not missions:
            if field and field[1] == "Id ritirati":
                if retired_seen:  # sostituirebbe la prima in silenzio: un id ritirato tornerebbe libero
                    raise GuideError(n, "seconda riga «**Id ritirati:**»: gli id vanno tutti nella prima")
                retired_seen = True
                retired = {i for i in re.split(r"[,\s]+", field[2]) if i}
                if bad := sorted(i for i in retired if not MISSION_ID.fullmatch(i)):
                    raise GuideError(n, f"id ritirato non valido: {bad[0]}")
            elif line.startswith("### Passo") or (field and field[1] == "Id"):
                raise GuideError(n, "testo di missione fuori da una missione (titolo «## Missione N — …»?)")
            continue
        mission = missions[-1]
        if step := STEP_TITLE.fullmatch(line):
            mission["steps"].append({"line": n, "voce": step[1], "fields": {}})
            continue
        if mission["steps"]:
            fields, keys, field = mission["steps"][-1]["fields"], STEP_KEYS, STEP_FIELD.fullmatch(line)
        else:
            fields, keys = mission["fields"], MISSION_KEYS
        if not field or field[1] not in keys:
            raise GuideError(n, f"testo non riconosciuto dentro la missione: {line[:60]}")
        key = keys[field[1]]
        if key in fields:
            raise GuideError(n, f"campo «{field[1]}» ripetuto")
        fields[key] = (n, field[2].strip())
    return retired, missions


def _value(fields: Fields, key: str) -> str:
    return fields[key][1] if key in fields else ""


def _step(block: dict[str, Any], mission_who: list[str]) -> dict[str, Any]:
    fields: Fields = block["fields"]
    undo = _value(fields, "non_si_annulla")
    risk = bool(undo) and not undo.lstrip("*").startswith("Niente")
    who = _value(fields, "chi").lower() or "capo"
    if who not in ("capo", "carlo"):
        raise GuideError(fields["chi"][0], f"«Chi» del passo non ammesso: {who}")
    if "chi" in fields and who == "carlo":
        if who not in mission_who:
            raise GuideError(fields["chi"][0], "passo di Carlo, ma Carlo non è in «Chi la fa» della missione")
        if risk:
            raise GuideError(fields["chi"][0], "passo di Carlo con rischio: Carlo non invia e non cancella")
    return {"voce": block["voce"], "fare": _value(fields, "fare"), "atteso": _value(fields, "atteso"),
            "monitor": _value(fields, "monitor"), "non_si_annulla": undo, "rischio": risk,
            "fermati": _value(fields, "fermati"), "chi": who}


def _mission(block: dict[str, Any]) -> dict[str, Any]:
    fields: Fields = block["fields"]
    who_text = _value(fields, "chi")
    if who_text not in WHO:
        raise GuideError(fields["chi"][0], f"«Chi la fa» non ammesso: {who_text}")
    voices: list[str] = []
    for step in block["steps"]:
        if step["voce"] in voices:
            raise GuideError(step["line"], f"voce {step['voce']} due volte nella stessa missione")
        voices.append(step["voce"])
    listed = [v.strip() for v in _value(fields, "voci").split(",") if v.strip()]
    if listed != voices:
        line = fields["voci"][0] if "voci" in fields else block["line"]
        raise GuideError(line, "la riga «Voci» è diversa dai passi della missione")
    return {"id": _value(fields, "id"), "titolo": block["titolo"], "obiettivo": _value(fields, "obiettivo"),
            "descrizione": _value(fields, "descrizione"), "chi": list(WHO[who_text]),
            "atteso": _value(fields, "atteso"), "non_si_annulla": _value(fields, "non_si_annulla"),
            "chiama_carlo": _value(fields, "chiama_carlo"),
            "passi": [_step(step, WHO[who_text]) for step in block["steps"]]}


def parse(text: str) -> list[dict[str, Any]]:
    """Le missioni nell'ordine della guida; `GuideError` se qualcosa non torna."""
    retired, blocks = _blocks(text)
    seen: set[str] = set()
    for block in blocks:
        if "id" not in block["fields"]:
            raise GuideError(block["line"], "missione senza **Id:**")
        line, mission_id = block["fields"]["id"]
        if not MISSION_ID.fullmatch(mission_id):
            raise GuideError(line, f"id non valido (M01, M02…): {mission_id}")
        if mission_id in retired:
            raise GuideError(line, f"id ritirato, non si riusa: {mission_id}")
        if mission_id in seen:
            raise GuideError(line, f"id doppio: {mission_id}")
        seen.add(mission_id)
    return [_mission(block) for block in blocks]


def render(missions: list[dict[str, Any]]) -> str:
    """Un a capo per campo (diff leggibili), sempre LF."""
    return json.dumps(missions, ensure_ascii=False, indent=1) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genera docs/collaudo/missioni.json dalla guida del collaudo")
    parser.add_argument("--da", type=Path, default=GUIDE, help="guida in markdown")
    parser.add_argument("--a", type=Path, default=MISSIONS)
    args = parser.parse_args(argv)
    try:
        missions = parse(args.da.read_bytes().decode("utf-8"))
    except GuideError as error:
        say(f"{args.da.name}, {error}", sys.stderr)
        return 1
    args.a.parent.mkdir(parents=True, exist_ok=True)
    args.a.write_bytes(render(missions).encode("utf-8"))
    say(f"scritto {args.a.name}: {len(missions)} missioni, {sum(len(m['passi']) for m in missions)} passi")
    return 0


if __name__ == "__main__":
    sys.exit(main())
