"""Fonti in ordine (spec Fase 10 §10.1): un solo classificatore, scoperta senza AI con la barra,
«Aggiungi a mano», avvisi email accesi davvero, errori della ricerca web in chiaro."""

from pathlib import Path

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.jobs import discovery, find_sources, websearch
from searchjob.jobs.models import Source
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR
PAGES = Path(__file__).parents[1] / "fixtures" / "pages"
HTML = {"https://acme.it/lavora-con-noi": (PAGES / "annuncio_jsonld.html").read_text(),
        "https://blog.it/consigli": "<html><body><p>Dieci consigli</p></body></html>",
        "https://cambiato.it/offerte": "<html><body>" + "".join(  # 3 collegamenti: niente browser nei test
            f'<a href="/offerta/{i}">Magazziniere {i}</a>' for i in range(3)) + "</body></html>"}


class Web:
    def __init__(self, urls: list[str], error: str | None = None) -> None:
        self.urls, self.last_error, self.queries = urls, error, []

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        self.queries.append(query)
        return [WebResult(url=u, title=u) for u in self.urls]


@pytest.fixture()
def profile(db: Session, monkeypatch: pytest.MonkeyPatch) -> Profile:
    owner = db.exec(select(User).where(User.is_superuser)).first()
    p = Profile(owner_id=owner.id, name="Fonti unite",  # type: ignore[union-attr]
                preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo"})
    db.add(p)
    db.commit()
    db.refresh(p)
    monkeypatch.setattr(find_sources, "_fetch", lambda session: lambda url: HTML.get(url, ""))
    monkeypatch.setattr(runner, "provider_factory",
                        lambda conn: pytest.fail("la scoperta delle fonti non usa l'AI"))
    return p


def _proposals(db: Session, profile: Profile) -> list[Source]:
    db.expire_all()
    return list(db.exec(select(Source).where(Source.profile_id == profile.id, Source.status == "proposta")).all())


def test_discovery_uses_the_single_classifier_without_ai(db: Session, profile: Profile,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    web = Web(["https://jobs.lever.co/acmefinta", "https://acme.it/lavora-con-noi", "https://blog.it/consigli"])
    monkeypatch.setattr(websearch, "get_backend", lambda: web)
    discovery.run_discovery(db, profile)
    found = {s.config["domain"]: s for s in _proposals(db, profile)}
    assert found["jobs.lever.co"].kind == "sito" and found["jobs.lever.co"].config["classe"] == "jsonld_ats"
    assert found["acme.it"].config["classe"] == "jsonld_ats"
    discovery.run_discovery(db, profile)  # di nuovo: nessun doppione per dominio
    assert len(_proposals(db, profile)) == len(found)


def test_discovery_task_has_progress_and_custom_roles(db: Session, profile: Profile,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    web = Web(["https://acme.it/lavora-con-noi"])
    monkeypatch.setattr(websearch, "get_backend", lambda: web)
    task = discovery.submit_discovery(db, profile.id, roles=["Carrellista"], zone="Brescia")
    tasks._execute(task.id)
    db.expire_all()
    done = db.get(tasks.Task, task.id)
    assert done.status == "done" and len(done.steps) >= 2  # type: ignore[union-attr]
    assert any("Carrellista" in q and "Brescia" in q for q in web.queries)


def test_web_search_failure_is_explained(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(websearch, "get_backend", lambda: Web([], error="Tavily non risponde (ConnectError)"))
    with pytest.raises(find_sources.SearchUnavailable, match="Tavily non risponde"):
        find_sources.find_sites(db, profile)


def test_add_by_hand_classifies_the_site(client, superuser_token_headers, db: Session,  # type: ignore[no-untyped-def]
                                         profile: Profile) -> None:
    r = client.post(f"{API}/profiles/{profile.id}/sources/manual", headers=superuser_token_headers,
                    json={"url": "https://acme.it/lavora-con-noi"})
    assert r.status_code == 200 and r.json()["status"] == "proposta"
    assert r.json()["config"]["classe"] == "jsonld_ats"
    bad = client.post(f"{API}/profiles/{profile.id}/sources/manual", headers=superuser_token_headers,
                      json={"url": "non è un indirizzo"})
    assert bad.status_code == 422


def test_email_only_turns_the_email_alerts_on(db: Session, profile: Profile) -> None:
    from searchjob.jobs.sources import ensure_default_sources

    ensure_default_sources(db, profile.id)
    proposal = Source(profile_id=profile.id, kind="sito", status="proposta", name="Indeed",
                      config={"url": "https://it.indeed.com", "domain": "indeed.com", "classe": "solo_email"})
    db.add(proposal)
    db.commit()
    done = find_sources.activate(db, profile, [("indeed.com", "solo_email")], confirmed=False)
    assert done[0].status == "solo_email" and "Collegamenti" in (done[0].guide or "")
    alerts = db.exec(select(Source).where(Source.profile_id == profile.id, Source.kind == "email_alert")).one()
    assert alerts.status == "attiva"


def test_private_addresses_are_never_fetched(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fetched: list[str] = []
    monkeypatch.setattr(find_sources, "_fetch", lambda session: lambda url: fetched.append(url) or "")
    monkeypatch.setattr(websearch, "get_backend", lambda: Web(["http://127.0.0.1:8000/api/v1/",
                                                               "http://192.168.1.10/offerte", "http://[::1]/x"]))
    assert find_sources.find_sites(db, profile).sites == [] and fetched == []


def test_relearn_asks_for_the_cost_first(client, superuser_token_headers, db: Session,  # type: ignore[no-untyped-def]
                                         profile: Profile) -> None:
    from searchjob.jobs.limits import limits

    source = Source(profile_id=profile.id, kind="recipe_page", status="da_aggiornare", name="Sito cambiato",
                    config={"url": "https://cambiato.it/offerte"})
    db.add(source)
    db.commit()
    if not limits(db).confirm_cost:
        pytest.skip("conferma del costo spenta nelle impostazioni di prova")
    r = client.post(f"{API}/sources/{source.id}/relearn", headers=superuser_token_headers, json={})
    assert r.status_code == 409 and "token" in r.json()["detail"]


def test_known_platform_is_proposed_even_if_the_page_does_not_answer(db: Session, profile: Profile,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    def down(url: str) -> str:
        raise httpx.ConnectError("sito irraggiungibile")

    monkeypatch.setattr(find_sources, "_fetch", lambda session: down)
    source = find_sources.add_by_hand(db, profile, "https://jobs.lever.co/acmefinta")
    assert source.status == "proposta" and source.config["classe"] == "jsonld_ats"


def test_key_source_stays_off_without_key(client, superuser_token_headers,  # type: ignore[no-untyped-def]
                                          monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import keys

    monkeypatch.setattr(keys, "has_key", lambda service: False)
    api, h = settings.API_V1_STR, superuser_token_headers
    pid = client.post(f"{api}/profiles/", json={"name": "SenzaChiave"}, headers=h).json()["id"]
    listed = client.get(f"{api}/profiles/{pid}/sources", headers=h).json()
    adzuna = next(s for s in listed if s["kind"] == "adzuna")
    assert adzuna["key_missing"].startswith("Serve la chiave Adzuna")
    assert next(s for s in listed if s["kind"] == "manual")["key_missing"] is None
    on = client.patch(f"{api}/sources/{adzuna['id']}", json={"status": "attiva"}, headers=h)
    assert on.status_code == 409 and "Serve la chiave Adzuna" in on.json()["detail"]
    off = client.patch(f"{api}/sources/{adzuna['id']}", json={"status": "disattiva"}, headers=h)
    assert off.status_code == 200 and off.json()["status"] == "disattiva"  # spegnere si può sempre
    monkeypatch.setattr(keys, "has_key", lambda service: True)
    assert client.patch(f"{api}/sources/{adzuna['id']}", json={"status": "attiva"}, headers=h).status_code == 200
