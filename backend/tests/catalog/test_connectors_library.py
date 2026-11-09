"""Libreria dei connettori `catalog/connectors.yaml` (spec Selezione rapida §5.1–5.2 e §13)."""

from pathlib import Path

import pytest
import yaml

from searchjob import catalog
from searchjob.catalog import connectors, files

RAW = yaml.safe_load((files.CATALOG_DIR / "connectors.yaml").read_text(encoding="utf-8"))


def test_every_entry_matches_the_schema() -> None:
    assert set(connectors.load_connectors()) == set(RAW)


def test_first_entries_of_the_library() -> None:
    lib = connectors.load_connectors()
    assert {"gmail", "outlook", "libero", "virgilio", "aruba", "aruba_pec", "yahoo", "icloud", "tiscali",
            "altro"} <= {k for k, v in lib.items() if v.tipo == "email"}
    assert {"tavily", "brave", "duckduckgo"} <= {k for k, v in lib.items() if v.tipo == "ricerca_web"}
    assert lib["jobspy"].tipo == "fonte" and lib["jobspy"].adattatore == "jobspy"
    assert any(v.tipo.startswith("mcp_") for v in lib.values())


def test_entries_with_terms_are_off_with_a_warning() -> None:
    with_terms = [v for v in connectors.load_connectors().values() if v.termini]
    assert with_terms, "almeno JobSpy ha i termini"
    assert all(v.predefinito == "spento" and v.termini.avviso for v in with_terms)
    assert all(v.predefinito == "spento" for v in connectors.load_connectors().values())


def test_terms_force_off_and_mcp_needs_target() -> None:
    with pytest.raises(ValueError):
        connectors.ConnectorSpec.model_validate({"nome": "X", "tipo": "fonte", "adattatore": "x", "predefinito": "acceso",
                                                 "termini": {"vietano_automazione": True, "avviso": "No"}})
    with pytest.raises(ValueError):
        connectors.ConnectorSpec.model_validate({"nome": "X", "tipo": "mcp_remoto"})
    with pytest.raises(ValueError):
        connectors.ConnectorSpec.model_validate({"nome": "X", "tipo": "mcp_locale", "comando": ["x", "{manca}"]})


def test_invalid_entries_are_skipped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    (tmp_path / "connectors.yaml").write_text(
        "buono: {nome: Buono, tipo: ricerca_web}\nrotto: {nome: Rotto, tipo: sconosciuto}\nvuoto:\n",
        encoding="utf-8")
    assert list(connectors.load_connectors()) == ["buono"]
    assert [i.id for i in catalog.query("connettori", "").items] == ["buono"]


def test_connettori_catalog_groups_and_no_secret_values() -> None:
    page = catalog.query("connettori", "", limit=200, admin=True)
    groups = {i.group for i in page.items}
    assert {"Email", "Ricerca web", "Portali di lavoro", "Strumenti MCP"} <= groups
    gmail = next(i for i in page.items if i.id == "gmail")
    assert [f["id"] for f in gmail.data["campi"]] == ["indirizzo", "password"]
    for item in page.items:
        for field in item.data.get("campi") or []:
            assert set(field) <= {"id", "etichetta", "tipo", "facoltativo"}, item.id  # nessun valore né nome segreto
    jobspy = next(i for i in page.items if i.id == "jobspy")
    assert "Termini d'uso" in jobspy.tags
    assert page.items[-1].id == "personalizzato"  # in fondo alla tendina


def test_local_commands_only_for_admin() -> None:
    admin = {i.id for i in catalog.query("connettori", "", limit=200, admin=True).items}
    user = {i.id for i in catalog.query("connettori", "", limit=200, admin=False).items}
    local = {k for k, v in connectors.load_connectors().items() if v.tipo == "mcp_locale"}
    assert local and local <= admin and not local & user


def test_email_presets_keep_their_groups() -> None:
    gmail = next(i for i in catalog.query("preset_email", "gmail").items if i.id == "gmail")
    assert gmail.group == "Email personale"


def test_fill_template() -> None:
    spec = connectors.load_connectors()["filesystem"]
    assert connectors.fill(spec.comando, {"cartella": "C:/Prove"})[-1] == "C:/Prove"
    with pytest.raises(ValueError):
        connectors.fill(spec.comando, {"cartella": ""})
