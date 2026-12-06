"""AI consigliata dalla memoria del PC (F41): nessuna dipendenza, memoria non leggibile non rompe nulla."""

import pytest
from fastapi.testclient import TestClient

from searchjob.core import sysinfo
from searchjob.core.config import settings

API = settings.API_V1_STR


def test_via_route_unreadable_memory(client: TestClient, superuser_token_headers: dict[str, str],
                                     monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sysinfo, "total_ram_gb", lambda: None)
    res = client.get(f"{API}/ai-advice", headers=superuser_token_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["ram_gb"] is None and body["way"] == "chiave" and "non riesco" in body["text"].lower()
    assert client.get(f"{API}/ai-advice").status_code in (401, 403)


@pytest.mark.parametrize(("ram", "way"), [(4.0, "chiave"), (8.0, "chiave"), (12.0, "piccolo"), (16.0, "locale"),
                                          (64.0, "locale")])
def test_advice_by_memory(ram: float, way: str) -> None:
    out = sysinfo.advice(ram)
    assert out.way == way and out.ram_gb == ram and out.text and "Exception" not in out.text


def test_real_reading_is_a_number_or_none() -> None:
    value = sysinfo.total_ram_gb()
    assert value is None or value > 0.5
