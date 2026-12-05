"""`scripts/collaudo_inventario.py`: dalle voci del collaudo rigenera l'inventario in Markdown. Solo dati finti."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "collaudo_inventario.py"
spec = importlib.util.spec_from_file_location("collaudo_inventario", SCRIPT)
assert spec and spec.loader
inventario = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventario)


def _row(id_: str, g: str, **kw: object) -> dict[str, object]:
    return {"id": id_, "g": g, "pagina": "/prova", "elemento": "Pulsante finto", "tipo": "pulsante",
            "passi": ["Premi il pulsante"], "atteso": "Succede qualcosa", "esterno": "no", "api": "", "noti": "",
            "tolta": False, **kw}


def test_groups_in_order_with_counts_and_escaped_cells(tmp_path: Path) -> None:
    voci, out = tmp_path / "voci.json", tmp_path / "inventario.md"
    rows = [_row("MON-01", "G15"), _row("AVV-01", "G01", passi=["Scegli a | b\npoi", "conferma"])]
    voci.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    assert inventario.main(["--voci", str(voci), "--out", str(out)]) == 0
    text = out.read_bytes().decode("utf-8")
    assert "\r" not in text and text.endswith("|\n")
    assert "Totale: 2 righe." in text
    assert "| id | pagina | elemento | passi | atteso | esterno |" in text
    assert text.index("## G01 Avvio e accesso (1 righe)") < text.index("## G15 Monitor ed errori degli agenti (1 righe)")
    assert "## G09 Candidature e invii (0 righe)" in text  # ogni gruppo compare, anche vuoto
    assert "| AVV-01 | /prova | Pulsante finto | Scegli a \\| b poi · conferma | Succede qualcosa | no |" in text


def test_check_mode_reports_an_inventory_out_of_date(tmp_path: Path) -> None:
    voci, out = tmp_path / "voci.json", tmp_path / "inventario.md"
    voci.write_text(json.dumps([_row("AVV-01", "G01")]), encoding="utf-8")
    args = ["--voci", str(voci), "--out", str(out)]
    assert inventario.main([*args, "--controlla"]) == 1  # manca
    inventario.main(args)
    assert inventario.main([*args, "--controlla"]) == 0
    voci.write_text(json.dumps([_row("AVV-01", "G01"), _row("AVV-02", "G01")]), encoding="utf-8")
    assert inventario.main([*args, "--controlla"]) == 1


def test_the_inventory_in_the_repo_matches_the_voci() -> None:
    assert inventario.main(["--controlla"]) == 0
