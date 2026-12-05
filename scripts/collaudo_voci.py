#!/usr/bin/env python3
# Adattato da genera_md.py (cartella di lavoro della fase A del collaudo, scritto per questo progetto; nessuna licenza esterna)
"""Converte la checklist del collaudo di Carlo nelle voci del repo (`docs/collaudo/voci.json`).

Conversione ripetibile: `prova` diventa `passi[0]`, `stato` e `nota` si scartano, `stato` «tolta» diventa
`tolta: true`. Se il file d'arrivo esiste, `passi` e `noti` già scritti per gli id presenti si conservano.
Uso: py -3 -I scripts/collaudo_voci.py --da <checklist.json> [--a docs/collaudo/voci.json]   (Linux: python3 -I)
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOCI = ROOT / "docs" / "collaudo" / "voci.json"
FIELDS = ("id", "g", "pagina", "elemento", "tipo", "passi", "atteso", "esterno", "api", "noti", "tolta")
# Riga «Difetti noti aperti» del piano del collaudo (docs/superpowers/plans/2026-12-05-collaudo-carlo.md)
NOTI: dict[str, str] = {
    **dict.fromkeys(("DOC-17", "DOC-18", "DOC-20", "AI-30"), "Difetto noto aperto: identità (D1)"),
    **dict.fromkeys(("DOC-10", "DOC-36", "AI-39"), "Difetto noto aperto: attesa del modello locale"),
    **dict.fromkeys(("MON-16", "MON-17", "MON-23", "MON-29"), "Difetto noto aperto: Monitor"),
    **dict.fromkeys(("CAND-14", "CAND-15"), "Difetto noto aperto: bacheca"),
    **dict.fromkeys(("AVV-01", "AVV-05"), "Difetto noto aperto: stallo del server su Windows"),
}


def _key(voce: dict[str, object]) -> tuple[str, str]:
    return str(voce["g"]), str(voce["id"])


def convert(rows: list[dict[str, str]], existing: list[dict[str, object]] | None = None) -> list[dict[str, object]]:
    """Le voci nel formato del repo, ordinate per gruppo e id; `passi` e `noti` già scritti non si perdono."""
    old = {str(v["id"]): v for v in existing or []}
    out: list[dict[str, object]] = []
    for row in rows:
        prev = old.get(row["id"])
        if prev is not None:  # id già scritto: passi e noti del file valgono anche se vuoti
            passi, noti = prev.get("passi", []), prev.get("noti", "")
        else:
            passi = [row["prova"]] if row.get("prova") else []
            noti = NOTI.get(row["id"], "")
        out.append({"id": row["id"], "g": row["g"], "pagina": row["pagina"], "elemento": row["elemento"],
                    "tipo": row["tipo"], "passi": passi, "atteso": row["atteso"], "esterno": row["esterno"],
                    "api": row["api"], "noti": noti, "tolta": row.get("stato") == "tolta"})
    seen = {str(v["id"]) for v in out}
    out += [v for i, v in old.items() if i not in seen]  # un id non si perde mai
    return sorted(out, key=_key)


def render(voci: list[dict[str, object]]) -> str:
    """Un a capo per voce (diff leggibili), sempre LF."""
    lines = [json.dumps(v, ensure_ascii=False) for v in voci]
    return "[\n" + ",\n".join(lines) + "\n]\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Converte la checklist del collaudo in docs/collaudo/voci.json")
    parser.add_argument("--da", type=Path, required=True, help="checklist.json di partenza")
    parser.add_argument("--a", type=Path, default=VOCI)
    args = parser.parse_args(argv)
    rows = json.loads(args.da.read_bytes().decode("utf-8"))
    existing = json.loads(args.a.read_bytes().decode("utf-8")) if args.a.is_file() else None
    voci = convert(rows, existing)
    args.a.parent.mkdir(parents=True, exist_ok=True)
    args.a.write_bytes(render(voci).encode("utf-8"))
    sys.stdout.write(f"scritto {args.a.name}: {len(voci)} voci\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
