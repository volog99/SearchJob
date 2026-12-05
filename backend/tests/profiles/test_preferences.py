import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.answers import (
    add_pending_question,
    find_answer,
    normalize_question,
    seed_from_sheet,
)
from searchjob.profiles.contacts import Contacts, effective_contacts
from searchjob.profiles.models import Profile
from searchjob.profiles.preferences import Preferences

API = settings.API_V1_STR


def test_empty_preferences_valid_and_roundtrip(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    assert Preferences.model_validate({}).include_no_salary is True
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Pref {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    assert client.put(f"{API}/profiles/{pid}/preferences", json={}, headers=h).status_code == 200
    body = {"roles_wanted": ["Magazziniere"], "radius_km": 30, "zone": "Bergamo", "salary_min": 1400}
    out = client.put(f"{API}/profiles/{pid}/preferences", json=body, headers=h).json()
    assert out["roles_wanted"] == ["Magazziniere"] and out["radius_km"] == 30
    assert client.get(f"{API}/profiles/{pid}/preferences", headers=h).json()["salary_min"] == 1400


def test_old_comma_strings_still_load() -> None:
    """Valori salvati come testo con le virgole (vecchio campo) diventano elenchi; vuoti e None restano validi."""
    prefs = Preferences.model_validate({"roles_wanted": "Magazziniere, Carrellista ,", "sectors_wanted": None,
                                        "companies_excluded": "", "roles_excluded": ["Cuoco"]})
    assert prefs.roles_wanted == ["Magazziniere", "Carrellista"]
    assert prefs.sectors_wanted == [] and prefs.companies_excluded == [] and prefs.roles_excluded == ["Cuoco"]


@pytest.mark.parametrize(("raw", "expected"), [("333 123 4567", "+393331234567"), ("+39 035 123456", "+39035123456"),
                                               ("chiamare dopo le 18", "chiamare dopo le 18"), (None, None)])
def test_phone_normalized_or_kept(raw: str | None, expected: str | None) -> None:
    assert Contacts(phone=raw).phone == expected


def test_effective_contacts_fallback_to_sheet_then_none(db: Session) -> None:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="C", sheet={"basics": {"email": "dal@cv.it", "phone": "3330000000"}},  # type: ignore[union-attr]
                contacts={"email": "lavoro@mail.it"})
    c = effective_contacts(p)
    assert c.email == "lavoro@mail.it" and c.phone == "+393330000000"
    assert effective_contacts(Profile(owner_id=owner.id, name="V")) == Contacts()  # type: ignore[union-attr]


def test_find_answer_normalizes_question(db: Session) -> None:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="A", sheet={"patenti": [{"categorie": ["B", "C"]}]})  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    seed_from_sheet(db, p)
    assert normalize_question("Possiedi la Patente?") == "possiedi la patente"
    ans = find_answer(db, p.id, "PATENTI possedute:")
    assert ans is not None and "B" in ans.answer
    assert find_answer(db, p.id, "Qual è la tua RAL attuale?") is None
    q = add_pending_question(db, p.id, "Qual è la tua RAL attuale?")
    assert q.pending and find_answer(db, p.id, "qual e la tua ral attuale") is None
