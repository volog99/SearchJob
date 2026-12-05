"""`scripts/collaudo_voci.py` e `docs/collaudo/voci.json`: schema, id e conversione dalla checklist. Solo dati finti."""

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "collaudo_voci.py"
spec = importlib.util.spec_from_file_location("collaudo_voci", SCRIPT)
assert spec and spec.loader
voci_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(voci_mod)

VOCI = ROOT / "docs" / "collaudo" / "voci.json"
GRUPPI = ROOT / "docs" / "collaudo" / "gruppi.json"
CHECKLIST = ROOT / "docs" / "superpowers" / "plans" / "2026-12-05-collaudo-carlo-checklist.json"
ESTERNO = {"no", "AI", "AI-cloud", "rete", "INVIO", "CANC"}
TIPI = {"id": str, "g": str, "pagina": str, "elemento": str, "tipo": str, "passi": list, "atteso": str,
        "esterno": str, "api": str, "noti": str, "tolta": bool}


def _load(path: Path) -> list[dict[str, object]]:
    data = json.loads(path.read_bytes().decode("utf-8"))
    assert isinstance(data, list)
    return data


def _riga(id_: str, g: str = "G01", **kw: str) -> dict[str, str]:
    return {"id": id_, "g": g, "pagina": "/prova", "elemento": "Pulsante finto", "tipo": "pulsante",
            "prova": "Premi il pulsante", "atteso": "Succede qualcosa", "esterno": "no", "api": "",
            "stato": "da fare", "nota": "", **kw}


def test_voci_schema() -> None:
    voci, gruppi = _load(VOCI), _load(GRUPPI)
    ids_gruppi = {g["id"] for g in gruppi}
    assert ids_gruppi == {f"G{n:02d}" for n in range(1, 17)}
    for g in gruppi:
        assert set(g) == {"id", "nome", "ordine", "dati", "irreversibile"}
        assert isinstance(g["irreversibile"], bool) and isinstance(g["ordine"], int)
    ids = [v["id"] for v in voci]
    assert len(ids) == len(set(ids))
    for v in voci:
        assert set(v) == set(TIPI), v["id"]
        for campo, tipo in TIPI.items():
            assert isinstance(v[campo], tipo), (v["id"], campo)
        assert re.fullmatch(r"[A-Z]+-\d{2,3}", str(v["id"])), v["id"]
        assert v["g"] in ids_gruppi and v["esterno"] in ESTERNO, v["id"]
        assert all(isinstance(p, str) for p in v["passi"]), v["id"]  # type: ignore[attr-defined]
        testo = json.dumps(v, ensure_ascii=False)
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", testo), f"email in {v['id']}"
        assert not re.search(r"\d{6,}", testo), f"numero lungo in {v['id']}"
    assert [(v["g"], v["id"]) for v in voci] == sorted((v["g"], v["id"]) for v in voci)  # type: ignore[type-var]


def test_conversione_conserva_id(tmp_path: Path) -> None:
    righe = _load(CHECKLIST)
    voci = voci_mod.convert(righe)  # type: ignore[arg-type]
    assert sorted(v["id"] for v in voci) == sorted(r["id"] for r in righe)
    assert all("stato" not in v and "nota" not in v and "prova" not in v for v in voci)
    # il file nel repo ha ogni id della checklist, con i campi presi dalla checklist uguali (passi e noti possono crescere)
    nel_repo = {str(v["id"]): v for v in _load(VOCI)}
    for riga in righe:
        assert riga["id"] in nel_repo, riga["id"]
        for campo in ("g", "pagina", "elemento", "tipo", "atteso", "esterno", "api"):
            assert nel_repo[riga["id"]][campo] == riga[campo], (riga["id"], campo)
    assert {v["id"] for v in voci if v["noti"]} >= {"DOC-17", "AI-39", "MON-29", "CAND-14", "AVV-05"}

    checklist, out = tmp_path / "c.json", tmp_path / "voci.json"
    checklist.write_text(json.dumps([_riga("B-02", "G02"), _riga("A-01"), _riga("A-02", stato="tolta")]),
                         encoding="utf-8")
    args = ["--da", str(checklist), "--a", str(out)]
    assert voci_mod.main(args) == 0
    primo = _load(out)
    assert [v["id"] for v in primo] == ["A-01", "A-02", "B-02"]
    assert primo[0]["passi"] == ["Premi il pulsante"] and primo[1]["tolta"] is True and primo[0]["tolta"] is False
    assert len(out.read_bytes().decode("utf-8").splitlines()) == 3 + 2  # una riga per voce più le parentesi
    primo[0]["passi"] = ["Apri la pagina", "Premi il pulsante"]
    primo[0]["noti"] = "difetto già scritto"
    out.write_bytes(voci_mod.render(primo).encode("utf-8"))
    assert voci_mod.main(args) == 0  # seconda conversione: i passi scritti sopravvivono
    secondo = _load(out)
    assert secondo[0]["passi"] == ["Apri la pagina", "Premi il pulsante"] and secondo[0]["noti"] == "difetto già scritto"


def test_id_gia_scritti_non_si_perdono_e_i_vuoti_valgono() -> None:
    esistenti: list[dict[str, object]] = [
        {**voci_mod.convert([_riga("A-01")])[0], "passi": [], "noti": ""},  # vuoti voluti: non si riempiono
        {**voci_mod.convert([_riga("Z-99", "G03")])[0], "passi": ["Passo scritto a mano"]},  # non più nella checklist
    ]
    voci = voci_mod.convert([_riga("A-01", "G01", prova="Prova della checklist")], esistenti)
    assert [v["id"] for v in voci] == ["A-01", "Z-99"]
    assert voci[0]["passi"] == [] and voci[0]["noti"] == ""
    assert voci[1]["passi"] == ["Passo scritto a mano"]
