"""Controllo del registro degli errori (mini-tappa «Regole degli errori»): colonne, regola e gravità di ogni riga di
`errori.md` e `errori-*.md`. Solo dati finti, più un giro sul registro vero."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "controlla_errori.py"
spec = importlib.util.spec_from_file_location("controlla_errori", SCRIPT)
assert spec and spec.loader
controlla = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controlla)

HEAD = "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"


@pytest.fixture(autouse=True)
def _only_table_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Qui le voci finte non citano controlli: la regola «mai più» ha i suoi test (`test_errori_mai_piu.py`)."""
    monkeypatch.setattr(controlla, "check_new", lambda _paths: [])


def _write(tmp_path: Path, name: str, rows: str) -> Path:
    path = tmp_path / name
    path.write_text("# Registro finto\n\n" + HEAD + rows, encoding="utf-8")
    return path


def test_cells_keep_escaped_pipes_as_text() -> None:
    row = r"| 4 | Filtro `grep -E a\|b` e x \| y | Medio | T1 | Regola `T \| None` |"
    assert controlla.cells(row) == ["4", "Filtro `grep -E a|b` e x | y", "Medio", "T1", "Regola `T | None`"]


def test_clean_files_have_no_problems(tmp_path: Path) -> None:
    good = _write(tmp_path, "errori.md", "| 1 | Errore | Banale | T1 | Regola `a \\| b` |\n"
                                          "| 2 | Altro | Critico | T2 | Altra regola |\n")
    tappa = _write(tmp_path, "errori-t3.md", "| T3-1 | Voce | Grave | T3 | Regola |\n")
    assert controlla.check([good, tappa]) == []


@pytest.mark.parametrize(("row", "words"), [
    ("| 5 | Pipe `a | b` nudo | Medio | T1 | Regola |", "colonne"),
    ("| 5 | Riga corta | Medio | T1 |", "colonne"),
    ("| 5 | Manca la fase | Banale | Regola `a | b` fine |", "codice"),  # 5 celle per caso (errore 295)
    ("| 5 | Senza regola | Medio | T1 |  |", "regola"),
    ("| 5 | Gravità strana | Bassa | T1 | Regola |", "Bassa"),
    ("| 5 | Gravità vuota |  | T1 | Regola |", "gravità"),
    ("| 5 | Minuscola | medio | T1 | Regola |", "medio"),
    ("| 5 |  | Medio | T1 | Regola |", "errore"),
    ("|  |  |  |  |  |", "errore"),  # riga tutta vuota: non è un separatore
    ("| | | | | |", "errore"),
])
def test_each_broken_row_is_reported_with_file_and_line(tmp_path: Path, row: str, words: str) -> None:
    path = _write(tmp_path, "errori-t9.md", "| 1 | Buona | Banale | T9 | Regola |\n" + row + "\n")
    [problem] = controlla.check([path])
    assert problem.startswith(f"{path}:6: ") and words.lower() in problem.lower()


def test_empty_number_cell_is_allowed(tmp_path: Path) -> None:
    path = _write(tmp_path, "errori-t9.md", "|  | Errore senza numero | Medio | T1 | Regola |\n")
    assert controlla.check([path]) == []


@pytest.mark.parametrize("separator", ["|---|---|---|---|---|", "| :--- | :-: | ---: | - | --- |"])
def test_separator_rows_are_skipped(tmp_path: Path, separator: str) -> None:
    path = _write(tmp_path, "errori-t9.md", separator + "\n")
    assert controlla.check([path]) == []


@pytest.mark.parametrize("row", [
    "| 5 | Il carattere ` da solo | Medio | T1 | Regola `a` |",
    "| 5 | Errore | Medio | T1 | Un ` legittimo nella regola |",
])
def test_a_single_legit_backtick_is_not_a_split_code(tmp_path: Path, row: str) -> None:
    path = _write(tmp_path, "errori-t9.md", row + "\n")
    assert controlla.check([path]) == []


def test_wrong_header_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "errori.md"
    path.write_text("| # | Errore | Fase/Task | Regola applicata | Gravità |\n|---|---|---|---|---|\n"
                    "| 1 | Errore | T1 | Regola | Medio |\n", encoding="utf-8")
    problems = controlla.check([path])
    assert problems[0].startswith(f"{path}:1: ") and "intestazione" in problems[0]


def test_main_fails_with_file_and_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "errori.md", "| 1 | Buona | Banale | T1 | Regola |\n")
    _write(tmp_path, "errori-t2.md", "| 1 | Rotta | Spreco | T2 | Regola |\n")
    (tmp_path / "altro.md").write_text("| 1 | non è un registro |\n", encoding="utf-8")
    assert controlla.main(tmp_path) == 1
    err = capsys.readouterr().err
    assert "errori-t2.md:5:" in err and "Spreco" in err and "altro.md" not in err


def test_main_passes_on_clean_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "errori.md", "| 1 | Buona | Banale | T1 | Regola |\n")
    assert controlla.main(tmp_path) == 0
    assert capsys.readouterr().err == ""


def test_real_registry_is_clean() -> None:
    files = controlla.registry_files(controlla.FOLDER)
    assert any(p.name == "errori.md" for p in files)
    assert controlla.check(files) == []
