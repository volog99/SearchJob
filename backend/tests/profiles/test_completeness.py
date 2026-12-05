import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from searchjob.core.config import settings
from searchjob.profiles.completeness import completeness

API = settings.API_V1_STR
FULL_PREFS = {"roles_wanted": ["Magazziniere"], "zone": "Bergamo"}
FULL_SHEET = {"basics": {"name": "Mario Finto"}, "work": [{"position": "Magazziniere", "name": "Alfa Srl"}],
              "education": [{"institution": "ITIS Finto"}], "skills": [{"name": "Muletto"}]}


@pytest.mark.parametrize("empty", [None, {}, {"roles_wanted": None, "zone": None, "radius_km": None}])
@pytest.mark.parametrize("sheet", [None, {}, {"basics": None, "work": None, "skills": None, "education": None}])
def test_empty_profile_lists_everything_for_search(empty: Any, sheet: Any) -> None:
    out = completeness(empty, sheet, "search")
    assert [m.key for m in out.missing] == ["roles", "zone", "work", "skills"]
    assert out.message == "Mancano: ruoli cercati, zona, esperienze, competenze — i punteggi degli annunci saranno bassi."
    assert {m.link for m in out.missing} == {"/preferenze", "/profilo?modifica=work", "/profilo?modifica=skills"}


def test_blank_strings_and_empty_items_count_as_missing() -> None:
    prefs = {"roles_wanted": ["", "  "], "zone": "   "}
    sheet = {"basics": {"name": " ", "location": {"city": ""}}, "work": [{"position": "", "name": None}],
             "skills": [{"name": None, "keywords": []}], "education": [{}]}
    assert [m.key for m in completeness(prefs, sheet, "search").missing] == ["roles", "zone", "work", "skills"]
    assert [m.key for m in completeness(prefs, sheet, "cv").missing] == ["name", "work", "education", "skills"]


def test_complete_profile_has_no_warning() -> None:
    for purpose in ("search", "cv"):
        out = completeness(FULL_PREFS, FULL_SHEET, purpose)
        assert out.missing == [] and out.message is None


def test_zone_from_sheet_city_is_enough() -> None:
    sheet = {**FULL_SHEET, "basics": {"location": {"city": "Bergamo"}}}
    assert completeness({"roles_wanted": ["Magazziniere"]}, sheet, "search").missing == []


def test_cv_message() -> None:
    out = completeness({}, {}, "cv")
    assert [m.key for m in out.missing] == ["name", "work", "education", "skills"]
    assert out.message is not None and out.message.startswith("Mancano: nome, esperienze, studi, competenze")


def test_api_owner_only(client: TestClient, normal_user_token_headers: dict[str, str],
                        superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Vuoto {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    r = client.get(f"{API}/profiles/{pid}/completeness", params={"purpose": "search"}, headers=h)
    assert r.status_code == 200 and [m["key"] for m in r.json()["missing"]] == ["roles", "zone", "work", "skills"]
    other = client.get(f"{API}/profiles/{pid}/completeness", params={"purpose": "cv"}, headers=normal_user_token_headers)
    assert other.status_code == 404
