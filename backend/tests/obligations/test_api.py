"""Route degli obblighi (spec Obblighi §3, §5, §7): sostegni separati dalle preferenze, registro CSV, proprietà."""

import uuid

from fastapi.testclient import TestClient

from searchjob.core.config import settings

API = settings.API_V1_STR


def test_obligation_routes(client: TestClient, superuser_token_headers: dict[str, str],
                           normal_user_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Obblighi API {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    client.put(f"{API}/profiles/{pid}/preferences", json={"zone": "Bergamo"}, headers=h)
    assert client.get(f"{API}/profiles/{pid}/obligations", headers=h).json() == []
    client.put(f"{API}/profiles/{pid}/supports", json=[{"kind": "naspi", "domanda": "2026-11-01"}], headers=h)
    assert client.get(f"{API}/profiles/{pid}/preferences", headers=h).json()["zone"] == "Bergamo"  # resta
    due = client.get(f"{API}/profiles/{pid}/obligations", headers=h).json()
    cpi = next(d for d in due if d["key"] == "contatto_cpi")
    assert cpi["due_on"] == "2026-11-16"
    body = {"kind": "naspi", "key": "contatto_cpi", "due_on": "2026-11-16", "done_on": "2026-11-12"}
    client.post(f"{API}/profiles/{pid}/obligations/done", json=body, headers=h)
    assert next(d for d in client.get(f"{API}/profiles/{pid}/obligations", headers=h).json()
                if d["key"] == "contatto_cpi")["state"] == "fatto"
    s = client.post(f"{API}/profiles/{pid}/summons", json={"at": "2026-11-20T09:30:00", "place": "CPI"}, headers=h).json()
    assert s["at"].startswith("2026-11-20T08:30")  # ora italiana salvata in UTC
    csv = client.get(f"{API}/profiles/{pid}/journal", params={"start": "2026-11-01", "end": "2026-11-30", "fmt": "csv"},
                     headers=h)
    assert csv.headers["content-type"].startswith("text/csv") and "Obbligo" in csv.content.decode("utf-8-sig")
    assert client.get(f"{API}/profiles/{pid}/obligations", headers=normal_user_token_headers).status_code == 404
