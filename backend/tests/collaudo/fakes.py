"""Voci e gruppi finti nel formato della tappa F1 (`docs/collaudo/voci.json`, `gruppi.json`)."""

import json
from pathlib import Path
from typing import Any


def item(item_id: str, g: str = "G01", **fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"id": item_id, "g": g, "pagina": "Pannello", "elemento": f"Elemento {item_id}",
                            "tipo": "pulsante", "passi": ["Apri il Pannello", "Premi il pulsante"],
                            "atteso": "Si apre la finestra", "esterno": "no", "api": "", "noti": "", "tolta": False}
    return base | fields


ITEMS = [item("AVV-01"), item("AVV-02"), item("AVV-05"), item("DOC-10", g="G03", esterno="AI-cloud")]
GROUPS = [{"id": "G01", "nome": "Avvio e accesso", "ordine": 1, "dati": "account nuovo", "irreversibile": False},
          {"id": "G03", "nome": "Documenti", "ordine": 3, "dati": "documenti finti", "irreversibile": False}]


def write_items(folder: Path, items: list[dict[str, Any]]) -> None:
    """Un oggetto per riga, come il file del repo."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = ",\n".join(json.dumps(i, ensure_ascii=False) for i in items)
    (folder / "voci.json").write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    (folder / "gruppi.json").write_text(json.dumps(GROUPS, ensure_ascii=False), encoding="utf-8")


def step(voce: str, chi: str = "capo", **fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"voce": voce, "fare": f"Prova {voce}", "atteso": "Va", "monitor": "", "non_si_annulla": "",
                            "rischio": False, "fermati": "", "chi": chi}
    return base | fields


def mission(mission_id: str, steps: list[dict[str, Any]], chi: list[str] | None = None, **fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"id": mission_id, "titolo": f"Missione {mission_id}", "obiettivo": "", "descrizione": "",
                            "chi": ["capo"] if chi is None else chi, "atteso": "Tutto va", "non_si_annulla": "",
                            "chiama_carlo": "", "passi": steps}
    return base | fields


# M01 solo del capo; M02 di capo e Carlo (un passo per colonna); AVV-05 condivisa tra M01 e M03 (come CAND-44).
MISSIONS = [mission("M01", [step("AVV-01"), step("AVV-05")]),
            mission("M02", [step("AVV-02"), step("DOC-10", chi="carlo")], chi=["capo", "carlo"]),
            mission("M03", [step("AVV-05")], chi=["capo", "carlo"])]


def write_missions(folder: Path, missions: list[dict[str, Any]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "missioni.json").write_text(json.dumps(missions, ensure_ascii=False, indent=1), encoding="utf-8")
