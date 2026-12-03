"""`scripts/classifica_fonti.py`: un giro parziale non sovrascrive il rapporto completo (revisione PR #42, punto 5)."""

import importlib.util
from pathlib import Path

import httpx
import pytest

from searchjob.catalog import UserSite
from searchjob.jobs import site_survey

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "classifica_fonti.py"
spec = importlib.util.spec_from_file_location("classifica_fonti", SCRIPT)
assert spec and spec.loader
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)

SITES = [UserSite(id="a", name="A", address=None, category="Prova"),
         UserSite(id="b", name="B", address=None, category="Prova")]


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[list[UserSite]]:
    saved: list[list[UserSite]] = []
    monkeypatch.setattr(script, "REPORTS", tmp_path)
    monkeypatch.setattr(script, "user_sites", lambda: list(SITES))
    monkeypatch.setattr(script, "save_user_sites", saved.append)
    monkeypatch.setattr(site_survey, "make_client",
                        lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    return saved


def test_full_run_writes_the_report(run: list[list[UserSite]], tmp_path: Path) -> None:
    assert script.main([]) == 0
    [report] = tmp_path.iterdir()
    assert report.name.endswith("-classificazione.md") and "| A |" in report.read_text(encoding="utf-8")
    assert [s.checked_on is not None for s in run[0]] == [True, True]


def test_partial_run_writes_a_separate_file(run: list[list[UserSite]], tmp_path: Path) -> None:
    full = tmp_path / "2026-12-03-classificazione.md"
    full.write_text("rapporto completo", encoding="utf-8")
    script.main(["b"])
    assert full.read_text(encoding="utf-8") == "rapporto completo"
    [partial] = [p for p in tmp_path.iterdir() if p != full]
    assert partial.name.endswith("-classificazione-parziale.md")
    assert "| B |" in partial.read_text(encoding="utf-8") and "| A |" not in partial.read_text(encoding="utf-8")
    assert [s.checked_on is not None for s in run[0]] == [False, True]  # l'elenco resta intero
