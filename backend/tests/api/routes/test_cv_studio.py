"""Studio «Crea CV» (spec Fase 11 §D): impostazioni, modifica della scheda, anteprima e foto."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.profiles.models import Profile
from tests.utils.docs import make_png

API = settings.API_V1_STR
SHEET = {"basics": {"name": "Marco Bianchi", "label": "Carrellista", "email": "m@esempio.it",
                    "summary": "Carrellista con patentino"},
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03",
                   "source": {"document_id": "11111111-1111-1111-1111-111111111111"}}],
         "skills": [{"name": "WMS"}, {"name": "Picking"}]}


@pytest.fixture()
def pid(client: TestClient, normal_user_token_headers: dict[str, str], db: Session, tmp_path, monkeypatch) -> str:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    pid = client.post(f"{API}/profiles/", json={"name": f"Studio {uuid.uuid4().hex[:12]}"}, headers=normal_user_token_headers).json()["id"]
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = SHEET  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    return pid


def test_settings_default_and_saved(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    h, url = normal_user_token_headers, f"{API}/profiles/{pid}/cv/settings"
    default = client.get(url, headers=h).json()
    assert default["order"][0] == "summary" and default["hidden"] == [] and default["photo"] is False
    saved = client.put(url, headers=h, json={"order": ["work", "inventata", "summary"], "hidden": ["languages", "x"],
                                             "highlight": ["WMS"], "photo": False}).json()
    assert saved["order"][:2] == ["work", "summary"] and "skills" in saved["order"] and "inventata" not in saved["order"]
    assert saved["hidden"] == ["languages"] and client.get(url, headers=h).json() == saved
    too_many = client.put(url, headers=h, json={"highlight": [f"c{i}" for i in range(13)]})
    assert too_many.status_code == 422


def test_edit_sheet_section_keeps_other_data_and_marks_manual(client: TestClient, normal_user_token_headers, pid, db) -> None:  # type: ignore[no-untyped-def]
    h = normal_user_token_headers
    r = client.put(f"{API}/profiles/{pid}/sheet/basics", headers=h, json={"label": "Magazziniere", "summary": None})
    basics = r.json()["sheet"]["basics"]
    assert r.status_code == 200 and basics["label"] == "Magazziniere" and basics["name"] == "Marco Bianchi"
    work = [{**SHEET["work"][0], "highlights": ["Carico di 120 pallet al giorno"]},  # type: ignore[index]
            {"name": "Nuova Srl", "position": "Mulettista"}]
    sheet = client.put(f"{API}/profiles/{pid}/sheet/work", headers=h, json=work).json()["sheet"]
    assert sheet["work"][0]["highlights"] == ["Carico di 120 pallet al giorno"]
    assert sheet["work"][0]["source"]["document_id"] == "11111111-1111-1111-1111-111111111111"
    assert sheet["work"][1]["source"]["manual"] is True
    assert client.put(f"{API}/profiles/{pid}/sheet/segreti", headers=h, json=[]).status_code == 404
    assert client.put(f"{API}/profiles/{pid}/sheet/work", headers=h, json={"no": 1}).status_code == 422


def test_preview_follows_draft_order_and_hidden_sections(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    draft = {**SHEET, "basics": {**SHEET["basics"], "summary": "Profilo scritto adesso"}}  # type: ignore[dict-item]
    for style in ("ats", "moderno"):
        html = client.post(f"{API}/profiles/{pid}/cv/preview", headers=normal_user_token_headers, json={
            "style": style, "sheet": draft,
            "settings": {"order": ["work", "summary"], "hidden": ["skills"], "highlight": []}}).text
        assert "Profilo scritto adesso" in html and "Picking" not in html
        assert html.index("Esperienza professionale") < html.index("Profilo scritto adesso")


def test_highlighted_skills_replace_the_list(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    html = client.post(f"{API}/profiles/{pid}/cv/preview", headers=normal_user_token_headers,
                       json={"style": "ats", "settings": {"highlight": ["Carrelli elevatori", "WMS"]}}).text
    assert "Carrelli elevatori, WMS" in html and "Picking" not in html


def test_photo_only_in_styles_with_photo(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    h = normal_user_token_headers
    r = client.post(f"{API}/profiles/{pid}/cv/photo", headers=h, files=[("file", ("io.png", make_png(), "image/png"))])
    assert r.status_code == 200 and r.json()["photo"] is True and r.json()["photo_document_id"]
    moderno = client.post(f"{API}/profiles/{pid}/cv/preview", headers=h, json={"style": "moderno"}).text
    ats = client.post(f"{API}/profiles/{pid}/cv/preview", headers=h, json={"style": "ats"}).text
    assert "data:image/jpeg;base64," in moderno and "data:image" not in ats
    off = client.put(f"{API}/profiles/{pid}/cv/settings", headers=h, json={**r.json(), "photo": False}).json()
    assert off["photo"] is False
    assert "data:image" not in client.post(f"{API}/profiles/{pid}/cv/preview", headers=h, json={"style": "moderno"}).text
    bad = client.post(f"{API}/profiles/{pid}/cv/photo", headers=h, files=[("file", ("x.pdf", b"%PDF", "application/pdf"))])
    assert bad.status_code == 422


def test_empty_profile_preview(client: TestClient, normal_user_token_headers) -> None:  # type: ignore[no-untyped-def]
    pid = client.post(f"{API}/profiles/", json={"name": f"Vuoto {uuid.uuid4().hex[:12]}"}, headers=normal_user_token_headers).json()["id"]
    r = client.post(f"{API}/profiles/{pid}/cv/preview", headers=normal_user_token_headers, json={"style": "ats"})
    assert r.status_code == 200 and "<html" in r.text and "None" not in r.text


def test_known_skill_route(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    url = f"{API}/profiles/{pid}/cv/known-skill"
    sheet = client.post(url, headers=normal_user_token_headers, json={"name": "SAP"}).json()["sheet"]
    assert [s["name"] for s in sheet["skills"]][-1] == "SAP"
    assert client.post(url, headers=normal_user_token_headers, json={"name": " "}).status_code == 422


def test_enrich_without_ai_says_why(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    r = client.post(f"{API}/profiles/{pid}/cv/enrich/questions", headers=normal_user_token_headers)
    assert r.status_code == 502 and "AI non disponibile" in r.json()["detail"]
    empty = client.post(f"{API}/profiles/{pid}/cv/enrich/points", headers=normal_user_token_headers,
                        json={"answers": []}).json()
    assert empty == {"proposals": [], "discarded": 0}
