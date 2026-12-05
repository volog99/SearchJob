"""Proposta dell'URL ATS di un'azienda cercata per nome, da `catalog/aziende_ats.yaml` (piano fonti-mappa F2)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.catalog import files
from searchjob.core.config import settings
from searchjob.jobs.sources.ats import companies

CATALOG = """aziende:
- {nome: Acme Italia, ats: join, slug: acme, url: 'https://join.com/companies/acme', annunci: 2}
- {nome: Super Acme, ats: teamtailor, slug: super, url: 'https://super.teamtailor.com', annunci: 9}
- {nome: Acme Icims, ats: icims, slug: x, url: 'https://x.icims.com', annunci: 1}
- {nome: Acme Falsa, ats: join, slug: y, url: 'https://evil.example/y', annunci: 1}
- {nome: Acme Scambiata, ats: join, slug: z, url: 'https://z.teamtailor.com', annunci: 1}
- riga rotta
"""


@pytest.fixture
def catalog_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    return tmp_path


@pytest.mark.parametrize("content", [None, "", "aziende:\n", "aziende: testo\n", "- elenco\n", "a: [\n"])
def test_missing_empty_or_broken_file_gives_nothing(catalog_dir: Path, content: str | None) -> None:
    if content is not None:
        (catalog_dir / companies.FILE).write_text(content, encoding="utf-8")
    assert companies.search("acme") == []


def test_search_by_name_only_supported_ats(catalog_dir: Path) -> None:
    (catalog_dir / companies.FILE).write_text(CATALOG, encoding="utf-8")
    found = companies.search("  ACME ")
    assert [(c.name, c.vendor, c.url) for c in found] == [
        ("Acme Italia", "join", "https://join.com/companies/acme"),  # prima chi inizia così
        ("Super Acme", "teamtailor", "https://super.teamtailor.com"),
    ]
    assert companies.search("a") == [] and companies.search("") == [] and companies.search("zzz") == []


def test_the_route_proposes_and_needs_login(
    catalog_dir: Path, client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    url = f"{settings.API_V1_STR}/sources/ats-companies"
    h = normal_user_token_headers
    assert client.get(url, params={"q": "acme"}, headers=h).json() == []
    (catalog_dir / companies.FILE).write_text(CATALOG, encoding="utf-8")
    body = client.get(url, params={"q": "super"}, headers=h).json()
    assert body == [{"name": "Super Acme", "vendor": "teamtailor", "url": "https://super.teamtailor.com"}]
    assert client.get(url, params={"q": "super"}).status_code == 401
