"""Chiusura del blocco: le voci dei file `errori-<tappa>.md` finiscono in fondo a `errori.md`, numerate (proposta 03/12,
voce 1). Solo dati finti."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "riunisci_errori.py"
spec = importlib.util.spec_from_file_location("riunisci_errori", SCRIPT)
assert spec and spec.loader
riunisci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(riunisci)

HEAD = "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"


@pytest.fixture(autouse=True)
def _only_table_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Qui le voci finte non citano controlli: la regola «mai più» ha i suoi test (`test_errori_mai_piu.py`)."""
    monkeypatch.setattr(riunisci.controlla, "check_new", lambda _paths: [])


def _folder(tmp_path: Path) -> Path:
    (tmp_path / "errori.md").write_text(
        "# Registro finto\n\n" + HEAD + "| 7 | Errore vecchio | Banale | T1 | Regola vecchia |\n"
        "| 9 | Altro errore | Medio | T2 | Regola `a \\| b` |", encoding="utf-8")  # senza a capo finale
    (tmp_path / "errori-t21.md").write_text(
        "# Errori della tappa T21\n\n" + HEAD + "| ? | Primo di T21 | Medio | T21 | Regola uno |\n"
        "| — | Secondo di T21 | Grave | T21 | Regola `x \\| y` |\n", encoding="utf-8")
    (tmp_path / "errori-t20.md").write_text("| 1 | Unico di T20 | Banale | T20 | Regola due |\n", encoding="utf-8")
    return tmp_path


def test_rows_appended_renumbered_in_tappa_order(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    assert riunisci.merge(folder) == 3
    lines = (folder / "errori.md").read_text(encoding="utf-8").splitlines()
    assert lines[-4:] == [
        "| 9 | Altro errore | Medio | T2 | Regola `a \\| b` |",
        "| 10 | Unico di T20 | Banale | T20 | Regola due |",
        "| 11 | Primo di T21 | Medio | T21 | Regola uno |",
        "| 12 | Secondo di T21 | Grave | T21 | Regola `x \\| y` |",
    ]


def test_tappa_files_removed_and_registry_untouched_above(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    before = (folder / "errori.md").read_text(encoding="utf-8")
    riunisci.merge(folder)
    assert sorted(p.name for p in folder.iterdir()) == ["errori.md"]
    assert (folder / "errori.md").read_text(encoding="utf-8").startswith(before)


def test_nothing_to_merge_leaves_registry_as_is(tmp_path: Path) -> None:
    (tmp_path / "errori.md").write_text("# Registro finto\n\n" + HEAD, encoding="utf-8")
    assert riunisci.merge(tmp_path) == 0
    assert (tmp_path / "errori.md").read_text(encoding="utf-8") == "# Registro finto\n\n" + HEAD


def test_empty_registry_starts_from_one(tmp_path: Path) -> None:
    (tmp_path / "errori.md").write_text(HEAD, encoding="utf-8")
    (tmp_path / "errori-t1.md").write_text("| x | Voce | Banale | T1 | Regola |\n", encoding="utf-8")
    riunisci.merge(tmp_path)
    assert (tmp_path / "errori.md").read_text(encoding="utf-8").endswith("| 1 | Voce | Banale | T1 | Regola |\n")


def test_tappa_order_is_natural(tmp_path: Path) -> None:
    (tmp_path / "errori.md").write_text(HEAD, encoding="utf-8")
    for n in (10, 2, 1):
        (tmp_path / f"errori-t{n}.md").write_text(f"| ? | Da T{n} | Banale | T{n} | Regola |\n", encoding="utf-8")
    riunisci.merge(tmp_path)
    rows = (tmp_path / "errori.md").read_text(encoding="utf-8").splitlines()[-3:]
    assert [r.split(" | ")[1] for r in rows] == ["Da T1", "Da T2", "Da T10"]


def test_failed_replace_leaves_everything_in_place(tmp_path: Path, monkeypatch) -> None:
    folder = _folder(tmp_path)
    before = (folder / "errori.md").read_text(encoding="utf-8")

    def broken(*_args: object) -> None:
        raise OSError("disco pieno finto")

    monkeypatch.setattr(riunisci.os, "replace", broken)
    with pytest.raises(OSError):
        riunisci.merge(folder)
    assert (folder / "errori.md").read_text(encoding="utf-8") == before
    assert sorted(p.name for p in folder.iterdir()) == ["errori-t20.md", "errori-t21.md", "errori.md"]


def test_file_without_rows_kept_with_warning(tmp_path: Path, capsys) -> None:
    folder = _folder(tmp_path)
    (folder / "errori-t3.md").write_text("Errore senza tabella, da sistemare a mano\n", encoding="utf-8")
    assert riunisci.merge(folder) == 3
    assert sorted(p.name for p in folder.iterdir()) == ["errori-t3.md", "errori.md"]
    assert "errori-t3.md" in capsys.readouterr().err


def test_second_run_after_failed_delete_adds_nothing(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    kept = (folder / "errori-t20.md").read_text(encoding="utf-8")
    riunisci.merge(folder)
    (folder / "errori-t20.md").write_text(kept, encoding="utf-8")  # come se la cancellazione fosse fallita
    after_first = (folder / "errori.md").read_text(encoding="utf-8")
    assert riunisci.merge(folder) == 0
    assert (folder / "errori.md").read_text(encoding="utf-8") == after_first
    assert not (folder / "errori-t20.md").exists()


def test_broken_rows_stop_the_merge_and_change_nothing(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    (folder / "errori-t22.md").write_text("| 1 | Voce senza regola | Basso | T22 |  |\n", encoding="utf-8")
    before = {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()}
    with pytest.raises(ValueError, match="errori-t22.md:1:"):
        riunisci.merge(folder)
    assert {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()} == before
