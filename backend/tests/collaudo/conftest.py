"""Registro del collaudo in una cartella temporanea, voci e gruppi finti nel formato della tappa F1."""

from collections.abc import Generator
from pathlib import Path

import pytest

from searchjob.collaudo import evidence, key, store
from searchjob.core.config import settings
from tests.collaudo.fakes import ITEMS, write_items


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
