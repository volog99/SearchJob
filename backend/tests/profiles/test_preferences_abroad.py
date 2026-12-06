"""Preferenze per altri profili (F42): ufficio, fuso, paesi, assunzione, partita IVA, livello, valuta. Tutte facoltative."""

import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from searchjob.core.config import settings
from searchjob.profiles.preferences import Preferences

API = settings.API_V1_STR


def test_via_route_roundtrip_and_old_profile_still_loads(client: TestClient,
                                                         normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Estero {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    body = {"work_modes": ["ibrido", "remoto"], "office_days_max": 2, "tz_diff_max": 3, "countries": ["Germania"],
            "legal_countries": ["Italia", "Germania"], "hiring_types": ["dipendente", "b2b"], "vat_threshold": 28000,
            "level": "senior", "currency": "EUR", "fx_rate": 1.0, "contracts": ["Tirocinio", "Graduate program"]}
    out = client.put(f"{API}/profiles/{pid}/preferences", json=body, headers=h).json()
    assert out["office_days_max"] == 2 and out["hiring_types"] == ["dipendente", "b2b"] and out["level"] == "senior"
    assert client.get(f"{API}/profiles/{pid}/preferences", headers=h).json()["countries"] == ["Germania"]
    assert client.put(f"{API}/profiles/{pid}/preferences", json={"office_days_max": 9}, headers=h).status_code == 422
    assert client.put(f"{API}/profiles/{pid}/preferences", json={"level": "dio"}, headers=h).status_code == 422


def test_empty_and_old_preferences_have_no_new_limits() -> None:
    p = Preferences.model_validate({"zone": "Bergamo", "radius_km": 20})
    assert p.office_days_max is None and p.tz_diff_max is None and p.level is None and p.currency is None
    assert p.countries == [] and p.legal_countries == [] and p.hiring_types == [] and p.vat_threshold is None
    assert p.for_ai() == {"zone": "Bergamo", "radius_km": 20}  # niente chiavi nuove se vuote


@pytest.mark.parametrize("bad", [{"office_days_max": -1}, {"office_days_max": 6}, {"tz_diff_max": 13},
                                 {"vat_threshold": -5}, {"fx_rate": 0}, {"currency": "euro"}, {"level": "capo"},
                                 {"hiring_types": ["schiavo"]}])
def test_invalid_values_rejected(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Preferences.model_validate(bad)


def test_currency_is_upper_cased_and_text_lists_split() -> None:
    p = Preferences.model_validate({"currency": "usd", "countries": "Germania, Spagna"})
    assert p.currency == "USD" and p.countries == ["Germania", "Spagna"]
