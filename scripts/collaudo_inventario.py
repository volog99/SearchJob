#!/usr/bin/env python3
# Adattato da genera_md.py (cartella di lavoro della fase A del collaudo, scritto per questo progetto; nessuna licenza esterna)
"""Rigenera l'inventario del collaudo di Carlo (`…-inventario.md`) dalla checklist (`…-checklist.json`).

L'inventario non si modifica a mano: si cambia la checklist e si rilancia questo script.
Uso: py -3 -I scripts/collaudo_inventario.py [--checklist FILE] [--out FILE] [--controlla]
     (Linux: python3 -I). `--controlla` non scrive nulla ed esce con 1 se l'inventario non è allineato.
"""
import argparse
import json
import sys
from pathlib import Path

PLANS = Path(__file__).resolve().parents[1] / "docs" / "superpowers" / "plans"
CHECKLIST = PLANS / "2026-12-05-collaudo-carlo-checklist.json"
INVENTORY = PLANS / "2026-12-05-collaudo-carlo-inventario.md"
GROUPS = {
    "G01": "Avvio e accesso", "G02": "Onboarding e profilo", "G03": "Documenti e identità",
    "G04": "Preferenze e banca risposte", "G05": "CV e lettere", "G06": "Fonti",
    "G07": "Ricerca e annunci", "G08": "Aziende e contatti", "G09": "Candidature e invii",
    "G10": "AI e Assistente", "G11": "Connettori, plugin e MCP", "G12": "Organizzazione",
    "G13": "Impostazioni", "G14": "Lavori pianificati", "G15": "Monitor ed errori degli agenti",
    "G16": "Operazioni distruttive",
}
COLUMNS = ("id", "pagina", "elemento", "prova", "atteso", "esterno")


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(rows: list[dict[str, str]]) -> str:
    """Il Markdown dell'inventario: un gruppo per sezione, nell'ordine d'uso, ogni gruppo anche se vuoto."""
    by_group: dict[str, list[dict[str, str]]] = {g: [] for g in GROUPS}
    for row in rows:
        by_group[row["g"]].append(row)  # un gruppo sconosciuto è un errore della checklist: si ferma
    lines = ["# Collaudo di Carlo — inventario", "",
             f"Generato da `scripts/collaudo_inventario.py` con `{CHECKLIST.name}`: non modificare a mano. "
             f"Totale: {len(rows)} righe.", ""]
    for group, items in by_group.items():
        lines += [f"## {group} {GROUPS[group]} ({len(items)} righe)", "",
                  "| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
        lines += ["| " + " | ".join(_cell(r[k]) for k in COLUMNS) + " |" for r in items]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rigenera l'inventario del collaudo dalla checklist")
    parser.add_argument("--checklist", type=Path, default=CHECKLIST)
    parser.add_argument("--out", type=Path, default=INVENTORY)
    parser.add_argument("--controlla", action="store_true", help="non scrive: esce con 1 se non è allineato")
    args = parser.parse_args(argv)
    text = render(json.loads(args.checklist.read_bytes().decode("utf-8")))
    if args.controlla:
        current = args.out.read_bytes().decode("utf-8") if args.out.is_file() else None
        if current != text:
            sys.stdout.write(f"inventario non allineato alla checklist: py -3 -I scripts/collaudo_inventario.py "
                             f"({args.out.name})\n")
            return 1
        return 0
    args.out.write_bytes(text.encode("utf-8"))  # sempre LF, anche su Windows
    sys.stdout.write(f"scritto {args.out.name}: {text.count(chr(10)) + 1} righe\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
