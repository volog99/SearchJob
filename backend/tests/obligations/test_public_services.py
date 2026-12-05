"""Servizi pubblici e avvisi normativi (T17, spec connettori e carriera §2.8): da regione ed età, entrambe facoltative."""

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from searchjob.core.config import settings
from searchjob.obligations import public_services as ps

API = settings.API_V1_STR
TODAY = date(2026, 12, 3)


def _keys(items: list[ps.PublicService]) -> set[str]:
    return {s.key for s in items}


@pytest.mark.parametrize(("birth", "expected"), [
    ("2000-05-10", (26, 26)), ("10/05/2000", (26, 26)), ("2000-12-31", (25, 25)),
    ("2000", (25, 26)), ("2000-05", (26, 26)), ("", None), (None, None), ("boh", None), ("3000-01-01", None),
])
def test_age_range(birth: str | None, expected: tuple[int, int] | None) -> None:
    assert ps.age_range(birth, TODAY) == expected


def test_without_region_or_age_every_service_is_shown() -> None:
    out = ps.services_for(None, None, TODAY)
    assert {"siisl", "cliclavoro", "gol", "garanzia_giovani", "its", "excelsior"} <= _keys(out.services)
    assert out.region is None and out.age_known is False
    assert all(s.link.startswith("https://") and s.source.startswith("https://") for s in out.services)
    assert all("{regione}" not in s.text for s in out.services)
    assert "non consulenza" in out.disclaimer


def test_garanzia_giovani_only_under_30() -> None:
    assert "garanzia_giovani" in _keys(ps.services_for(None, "1996-12-04", TODAY).services)  # 29 anni
    assert "garanzia_giovani" not in _keys(ps.services_for(None, "1996-01-01", TODAY).services)  # 30 anni
    assert "garanzia_giovani" in _keys(ps.services_for(None, "1996", TODAY).services)  # 29 o 30: nel dubbio sì


def test_region_personalizes_the_text() -> None:
    out = ps.services_for("  emilia-romagna ", None, TODAY)
    assert out.region == "Emilia-Romagna"
    gol = next(s for s in out.services if s.key == "gol")
    assert "Emilia-Romagna" in gol.text


def test_notices_are_prudent_with_source_and_date() -> None:
    notices = {n.key: n for n in ps.services_for(None, None, TODAY).notices}
    assert set(notices) == {"dimissioni_fc", "collocamento_mirato"}
    for n in notices.values():
        assert n.source.startswith("https://") and n.law and n.verified_on <= TODAY
    assert "NASpI" in notices["dimissioni_fc"].text
    assert notices["collocamento_mirato"].app_link == "/preferenze"


def test_catalog_entries_are_complete() -> None:
    for entry in ps.load_catalog()["servizi"]:
        assert {"chiave", "titolo", "testo", "link", "fonte", "verificato_il"} <= set(entry)


def test_public_services_route(client: TestClient, superuser_token_headers: dict[str, str],
                               normal_user_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Servizi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    empty = client.get(f"{API}/profiles/{pid}/public-services", headers=h)
    assert empty.status_code == 200 and empty.json()["region"] is None and empty.json()["services"]
    client.put(f"{API}/profiles/{pid}/sheet/basics", headers=h,
               json={"name": "Prova", "birthDate": "1990-01-01", "location": {"city": "Bologna"}})
    data = client.get(f"{API}/profiles/{pid}/public-services", headers=h).json()
    assert data["region"] == "Emilia-Romagna" and data["age_known"] is True
    assert "garanzia_giovani" not in {s["key"] for s in data["services"]}
    assert client.get(f"{API}/profiles/{pid}/public-services", headers=normal_user_token_headers).status_code == 404
