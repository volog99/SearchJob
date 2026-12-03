"""Chiusura del blocco: le voci dei file `errori-<tappa>.md` finiscono in fondo a `errori.md`, numerate (proposta 03/12,
voce 1). Solo dati finti."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "riunisci_errori.py"
spec = importlib.util.spec_from_file_location("riunisci_errori", SCRIPT)
assert spec and spec.loader
riunisci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(riunisci)

HEAD = "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"


def _folder(tmp_path: Path) -> Path:
    (tmp_path / "errori.md").write_text(
        "# Registro finto\n\n" + HEAD + "| 7 | Errore vecchio | Banale | T1 | Regola vecchia |\n"
        "| 9 | Altro errore | Medio | T2 | Regola `a | b` |", encoding="utf-8")  # senza a capo finale
    (tmp_path / "errori-t21.md").write_text(
        "# Errori della tappa T21\n\n" + HEAD + "| ? | Primo di T21 | Medio | T21 | Regola uno |\n"
        "| — | Secondo di T21 | Grave | T21 | Regola `x | y` |\n", encoding="utf-8")
    (tmp_path / "errori-t20.md").write_text("| 1 | Unico di T20 | Basso | T20 | Regola due |\n", encoding="utf-8")
    return tmp_path


def test_rows_appended_renumbered_in_tappa_order(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    assert riunisci.merge(folder) == 3
    lines = (folder / "errori.md").read_text(encoding="utf-8").splitlines()
    assert lines[-4:] == [
        "| 9 | Altro errore | Medio | T2 | Regola `a | b` |",
        "| 10 | Unico di T20 | Basso | T20 | Regola due |",
        "| 11 | Primo di T21 | Medio | T21 | Regola uno |",
        "| 12 | Secondo di T21 | Grave | T21 | Regola `x | y` |",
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
