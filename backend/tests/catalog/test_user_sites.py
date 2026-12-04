"""Elenco delle fonti dell'utente (`catalog/user_sites.yaml`, spec estrazione locale §3): lettura e scrittura."""

from pathlib import Path

import pytest

from searchjob.catalog import UserSite, files, save_user_sites, user_sites


def test_real_list_is_clean() -> None:
    sites = user_sites()
    assert len(sites) > 100
    ids = [s.id for s in sites]
    assert len(ids) == len(set(ids))
    for site in sites:
        assert site.name and site.category
        assert site.address is None or ("/" not in site.address and " " not in site.address), site.id
    # tolti per scelta dell'utente (spec §2): mai nell'elenco
    for banned in ("facebook.com", "t.me", "discord.com", "upwork.com", "fiverr.com", "taskrabbit.com"):
        assert all(s.address != banned for s in sites)
    assert next(s for s in sites if s.name == "Informagiovani").address is None  # non si indovinano domini


def test_missing_or_empty_file_gives_empty_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    assert user_sites() == []
    (tmp_path / "user_sites.yaml").write_text("", encoding="utf-8")
    assert user_sites() == []


def test_save_keeps_fields_and_reads_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    sites = [UserSite(id="no", name="No", address="no.it", category="Prova"),
             UserSite(id="senza", name="Senza indirizzo", address=None, category="Prova", outcome="layout",
                      checked_on="2026-12-03")]
    save_user_sites(sites)
    text = (tmp_path / "user_sites.yaml").read_text(encoding="utf-8")
    assert text.startswith("#") and "'no'" in text  # id «no» tra virgolette: YAML 1.1 lo leggerebbe come False
    assert user_sites() == sites


def test_page_and_reason_are_optional_and_saved_only_when_present(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    old = "vecchio:\n  nome: Vecchio\n  indirizzo: vecchio.it\n  categoria: Prova\n  esito: layout\n"
    (tmp_path / "user_sites.yaml").write_text(old, encoding="utf-8")
    assert user_sites()[0].page is None and user_sites()[0].reason is None  # yaml senza i campi nuovi: funziona
    sites = [UserSite(id="giornale", name="Giornale", address="giornale.it", category="Prova", outcome="layout",
                      checked_on="2026-12-04", page="https://giornale.it/lavoro", reason="Serve imparare la pagina"),
             UserSite(id="home", name="Home", address="home.it", category="Prova", outcome="jsonld_ats",
                      reason="Dati strutturati")]
    save_user_sites(sites)
    text = (tmp_path / "user_sites.yaml").read_text(encoding="utf-8")
    assert "pagina: https://giornale.it/lavoro" in text and "motivo: Serve imparare la pagina" in text
    assert text.count("pagina:") == 1  # niente «pagina: null» per chi usa la home
    assert user_sites() == sites
