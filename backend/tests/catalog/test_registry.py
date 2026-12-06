"""Registro dei cataloghi: ricerca senza accenti, sinonimi, limite, file mancanti, tipi predefiniti."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from searchjob import catalog
from searchjob.catalog import files, registry
from searchjob.catalog.registry import CatalogItem, Entry
from searchjob.jobs import esco

ESCO_FIX = Path(__file__).parents[1] / "fixtures" / "esco"


@pytest.fixture()
def fake_type() -> Iterator[str]:
    items = [Entry(CatalogItem(id="cc", label="Città di Castello", group="PG")),
             Entry(CatalogItem(id="mag", label="Magazziniere"), keywords=["mulettista", "carrellista"]),
             Entry(CatalogItem(id="seg", label="Segretaria")),
             Entry(CatalogItem(id="loc", label="Solo admin"), admin_only=True)]
    catalog.register("_prova", lambda: items, system_search="locale")
    yield "_prova"
    registry.unregister("_prova")


def test_search_ignores_case_and_accents(fake_type: str) -> None:
    page = catalog.query(fake_type, "CITTA di")
    assert [i.id for i in page.items] == ["cc"] and page.total == 1 and page.system_search == "locale"


def test_search_by_synonym_and_limit(fake_type: str) -> None:
    assert [i.id for i in catalog.query(fake_type, "mulettista").items] == ["mag"]
    page = catalog.query(fake_type, "", limit=1)
    assert len(page.items) == 1 and page.total == 3  # la voce solo per l'amministratore non si conta


def test_admin_only_entries(fake_type: str) -> None:
    assert "loc" not in [i.id for i in catalog.query(fake_type, "").items]
    assert "loc" in [i.id for i in catalog.query(fake_type, "", admin=True).items]


def test_unknown_type_raises() -> None:
    with pytest.raises(KeyError):
        catalog.query("inesistente", "")


def test_loader_error_gives_empty_page() -> None:
    def broken() -> list[Entry]:
        raise OSError("file mancante")

    catalog.register("_rotto", broken)
    try:
        page = catalog.query("_rotto", "x")
        assert page.items == [] and page.total == 0
    finally:
        registry.unregister("_rotto")


def test_builtin_types_are_registered() -> None:
    assert {"provider", "modelli", "comuni", "ruoli", "settori", "agenzie", "portali", "preset_email",
            "connettori", "plugin", "fonti_api"} <= set(catalog.types())


def test_missing_yaml_files_give_empty_pages(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    for tipo in ("provider", "portali", "preset_email", "connettori", "plugin"):
        assert catalog.query(tipo, "").items == [], tipo


def test_yaml_cache_reloads_when_file_changes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    path = tmp_path / "plugins.yaml"
    path.write_text("{}\n", encoding="utf-8")
    assert catalog.query("plugin", "").items == []
    path.write_text("demo: {nome: Demo, descrizione: Un plugin finto}\n", encoding="utf-8")
    import os
    os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
    assert [i.label for i in catalog.query("plugin", "").items] == ["Demo"]


def test_broken_yaml_keeps_last_good_version(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    path = tmp_path / "rotto.yaml"
    path.write_text("a: {nome: A}\n", encoding="utf-8")
    assert files.load_yaml("rotto.yaml") == {"a": {"nome": "A"}}
    path.write_text("a: [non chiusa\n", encoding="utf-8")  # salvato a metà o scritto male
    os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
    assert files.load_yaml("rotto.yaml") == {"a": {"nome": "A"}}
    (tmp_path / "nuovo.yaml").write_text("x: [", encoding="utf-8")
    assert files.load_yaml("nuovo.yaml") == {}


def test_builtin_flag_set_only_after_registration(monkeypatch: pytest.MonkeyPatch) -> None:
    import searchjob.catalog.builtin as builtin

    def boom() -> None:
        raise RuntimeError("caricamento fallito")

    monkeypatch.setattr(registry, "_builtin_done", False)
    monkeypatch.setattr(builtin, "register_builtin", boom)
    with pytest.raises(RuntimeError):
        registry._ensure_builtin()
    assert registry._builtin_done is False  # al prossimo accesso riprova


def test_providers_catalog() -> None:
    page = catalog.query("provider", "")
    ids = [i.id for i in page.items]
    assert {"anthropic", "openai", "ollama", "lmstudio"} <= set(ids)
    ollama = next(i for i in page.items if i.id == "ollama")
    assert ollama.data["tipo"] == "locale" and ollama.data["url"].startswith("http://localhost")
    assert catalog.query("provider", "claude").items[0].id == "anthropic"


def test_models_filter_by_provider() -> None:
    page = catalog.query("modelli", "", filters={"provider": "ollama"})
    assert page.items and all(i.data["provider"] == "ollama" for i in page.items)
    assert all("Gratis" in i.tags for i in page.items)


def test_models_grouped_by_provider_display_name() -> None:
    page = catalog.query("modelli", "", limit=200, filters={"provider": "deepseek"})
    assert page.items and {i.group for i in page.items} == {"DeepSeek"}


def test_comuni_search_accents_and_province() -> None:
    page = catalog.query("comuni", "forli")
    assert page.items[0].label == "Forlì" and page.items[0].group == "FC"
    assert all(i.group == "PD" for i in catalog.query("comuni", "abano pd").items)
    big = catalog.query("comuni", "", limit=50)
    assert len(big.items) == 50 and big.total > 7000


@pytest.fixture()
def esco_index(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(esco, "ESCO_DIR", ESCO_FIX)
    esco.load_index.cache_clear()
    yield
    esco.load_index.cache_clear()


@pytest.mark.usefixtures("esco_index")
def test_roles_from_esco_with_synonyms_and_isco_group() -> None:
    page = catalog.query("ruoli", "mulettista")
    assert page.items[0].label.lower() == "carrellista"
    mag = catalog.query("ruoli", "magazziniere").items[0]
    assert mag.group == "Impiegati" and "addetto al magazzino" in mag.description


def test_roles_without_esco_is_empty(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)
    esco.load_index.cache_clear()
    try:
        assert catalog.query("ruoli", "magazziniere").items == []
    finally:
        esco.load_index.cache_clear()


def test_sectors_agencies_api_sources() -> None:
    assert "Logistica e magazzino" in [i.label for i in catalog.query("settori", "logist").items]
    assert "Randstad" in [i.label for i in catalog.query("agenzie", "").items]
    assert "greenhouse" in [i.id for i in catalog.query("fonti_api", "").items]


def test_email_presets_and_connectors() -> None:
    gmail = next(i for i in catalog.query("preset_email", "gmail").items if i.id == "gmail")
    assert gmail.data["smtp"]["host"] == "smtp.gmail.com" and "gmail.com" in gmail.data["domini"]
    assert {i.data["tipo"] for i in catalog.query("preset_email", "").items} == {"email"}
    assert catalog.query("plugin", "").items == []


def test_portals_catalog_and_helpers() -> None:
    from searchjob.catalog import portals

    assert portals.portal_ids() == ("linkedin", "indeed")
    assert portals.portal_for_host("it.indeed.com") == "indeed"
    assert portals.portal_for_host("www.linkedin.com") == "linkedin"
    assert portals.portal_for_host("esempio.it") is None and portals.portal_for_host("") is None
    assert portals.portal_for_host("www.infojobs.it") is None  # chiuso a fine 2025
    item = next(i for i in catalog.query("portali", "").items if i.id == "indeed")
    assert item.data["vietano_automazione"] is True


def test_all_catalog_files_parse() -> None:
    import yaml

    for path in sorted(files.CATALOG_DIR.glob("*.yaml")):
        assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict), path.name


def _same_mtime(path: Path, mtime_ns: int) -> None:
    os.utime(path, ns=(mtime_ns, mtime_ns))  # due scritture nello stesso «tick» dell'orologio (Windows, ~15 ms)


def test_external_edit_with_same_mtime_is_read_again_by_size(monkeypatch: pytest.MonkeyPatch,
                                                             tmp_path: Path) -> None:
    """Errori 597 e 652: stesso mtime, dimensione diversa → la dimensione nella chiave fa rileggere il file
    (con la stessa dimensione resta il limite scritto in files.py; le nostre scritture le copre save_yaml)."""
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    path = tmp_path / "siti.yaml"
    path.write_text("a: 1\n", encoding="utf-8")
    before = path.stat().st_mtime_ns
    assert files.load_yaml("siti.yaml") == {"a": 1}
    path.write_text("a: 1\nb: 2\n", encoding="utf-8")  # modificato a mano, stesso mtime
    _same_mtime(path, before)
    assert files.load_yaml("siti.yaml") == {"a": 1, "b": 2}


def test_save_yaml_is_read_again_even_with_same_mtime_and_size(monkeypatch: pytest.MonkeyPatch,
                                                               tmp_path: Path) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    files.save_yaml("siti.yaml", {"a": "vecchio"})
    path = tmp_path / "siti.yaml"
    before, size = path.stat().st_mtime_ns, path.stat().st_size
    assert files.load_yaml("siti.yaml") == {"a": "vecchio"}
    files.save_yaml("siti.yaml", {"a": "recente"})  # stessa lunghezza: la dimensione da sola non basta
    _same_mtime(path, before)
    assert path.stat().st_size == size  # la condizione su cui si regge il test
    assert files.load_yaml("siti.yaml") == {"a": "recente"}


def test_no_duplicate_keys_in_catalog_yaml() -> None:
    import yaml

    class Strict(yaml.SafeLoader):
        pass

    def mapping(loader: yaml.SafeLoader, node: yaml.MappingNode) -> dict:
        keys = [loader.construct_object(k) for k, _ in node.value]
        dup = {k for k in keys if keys.count(k) > 1}
        assert not dup, f"chiavi doppie {dup} alla riga {node.start_mark.line + 1}"
        return loader.construct_mapping(node)

    Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    for path in sorted(files.CATALOG_DIR.glob("*.yaml")):
        yaml.load(path.read_text(encoding="utf-8"), Loader=Strict)  # noqa: S506
