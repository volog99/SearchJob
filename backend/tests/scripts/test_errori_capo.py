"""File degli errori per il capo: generato dal registro, deterministico. Solo dati finti."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "errori_capo.py"
spec = importlib.util.spec_from_file_location("errori_capo", SCRIPT)
assert spec and spec.loader
capo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capo)

HEAD = "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"


def _folder(tmp_path: Path) -> Path:
    (tmp_path / "errori.md").write_text(
        "# Registro finto\n\n" + HEAD
        + "| 1 | Test scritto dopo il codice (03/12/2026) | Medio | T1 | Prima il test. Controllo: `backend/tests/test_x.py::test_a` |\n"
        "| 2 | Altro errore | Grave | T2 | Regola a mano [scritta: nessun controllo] |\n"
        "| 3 | Terzo con `a \\| b` | Banale | T3 | Regola semplice |\n", encoding="utf-8")
    (tmp_path / "errori-t9.md").write_text(
        "# T9\n\n" + HEAD + "| ? | Voce di tappa | Critico | T9 | Regola nuova |\n", encoding="utf-8")
    (tmp_path / "categorie-errori.json").write_text(json.dumps(
        [{"categoria": "Test e codice", "controlli": [], "parole": [], "voci": [1]}]), encoding="utf-8")
    return tmp_path


def test_indici_voci_e_controlli(tmp_path: Path) -> None:
    text = capo.build(_folder(tmp_path))
    assert "Grave: 1" in text and "Critico: 1" in text and "Medio: 1" in text and "Banale: 1" in text
    assert "## Test e codice" in text and "## Altre" in text
    assert "**1**" in text and "03/12/2026" in text
    assert "`backend/tests/test_x.py::test_a`" in text  # controllo che lo fa rispettare
    assert "a mano" in text
    assert "a | b" in text  # la barra dentro il testo resta testo
    assert "Voce di tappa" in text  # anche le bozze non ancora riunite


def test_deterministico_e_vuoto(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    assert capo.build(folder) == capo.build(folder)
    empty = tmp_path / "vuoto"
    empty.mkdir()
    (empty / "errori.md").write_text("# Vuoto\n", encoding="utf-8")
    assert "Nessun errore" in capo.build(empty)


def test_scrive_il_file(tmp_path: Path) -> None:
    out = tmp_path / "out" / "errori-e-soluzioni.md"
    capo.write(_folder(tmp_path), out)
    assert out.read_text(encoding="utf-8").startswith("# Errori e soluzioni")
