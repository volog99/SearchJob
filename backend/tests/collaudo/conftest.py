"""Registro del collaudo in una cartella temporanea, voci e gruppi finti nel formato della tappa F1."""

import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest

from searchjob.collaudo import evidence, key, store
from searchjob.core.config import settings


def item(item_id: str, g: str = "G01", **fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"id": item_id, "g": g, "pagina": "Pannello", "elemento": f"Elemento {item_id}",
                            "tipo": "pulsante", "passi": ["Apri il Pannello", "Premi il pulsante"],
                            "atteso": "Si apre la finestra", "esterno": "no", "api": "", "noti": "", "tolta": False}
    return base | fields


ITEMS = [item("AVV-01"), item("AVV-02"), item("AVV-05"), item("DOC-10", g="G03", esterno="AI-cloud")]
GROUPS = [{"id": "G01", "nome": "Avvio e accesso", "ordine": 1, "dati": "account nuovo", "irreversibile": False},
          {"id": "G03", "nome": "Documenti", "ordine": 3, "dati": "documenti finti", "irreversibile": False}]


def write_items(folder: Path, items: list[dict[str, Any]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    lines = ",\n".join(json.dumps(i, ensure_ascii=False) for i in items)
    (folder / "voci.json").write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    (folder / "gruppi.json").write_text(json.dumps(GROUPS, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def docs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "repo-docs"
    write_items(folder, ITEMS)
    monkeypatch.setattr(store, "DOCS_DIR", folder)
    monkeypatch.setattr(store, "_version", lambda: "abc1234")
    return folder


@pytest.fixture
def reg(tmp_path: Path, docs: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Path]:
    path = tmp_path / "registro"
    monkeypatch.setattr(settings, "COLLAUDO_DIR", str(path))
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "capo")
    evidence.forget()
    key.forget()
    yield path
    evidence.forget()
    key.forget()
