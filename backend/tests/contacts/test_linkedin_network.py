"""Rete LinkedIn nella rubrica (spec funzioni §2.1, scelta 2b): anteprima, import, vista nascosta, «Chi conosco qui»,
blocchi e privacy delle bozze verso l'AI. Solo dati finti; provider finto."""

import io
import json
import uuid
import zipfile
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.contacts.models import Contact
from searchjob.contacts.service import ContactIn, LinkIn, merge, upsert_contact
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
DRAFT = {"paragraphs": ["ho visto che la vostra azienda cerca un magazziniere.", "Grazie e cordiali saluti."]}
CSV = ('Notes:\n"Some email addresses are missing."\n\n'
       "First Name,Last Name,URL,Email Address,Company,Position,Connected On\n"
       "Giulia,Verdi,https://www.linkedin.com/in/giulia-verdi-finta,,Ditta Finta Srl,Magazziniera,05 Dec 2026\n"
       "Paolo,Neri,https://www.linkedin.com/in/paolo-neri-finto,paolo@finto.it,Altra Finta,Autista,1 Jan 2020\n"
       ",,,,,,\n")


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Rete {uuid.uuid4().hex[:12]}", sheet={"basics": {"name": "Luca Finto"}})
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    job = Job(profile_id=p.id, status="pronto", data={"title": "Magazziniere", "company": "Ditta Finta S.r.l."})
    db.add(job)
    db.commit()
    fake = FakeProvider([json.dumps(DRAFT)] * 5)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return {"db": db, "p": p, "job": job, "fake": fake, "h": superuser_token_headers, "client": client}


def _upload(env: dict[str, Any], path: str, name: str, data: bytes, **form: str) -> Any:
    return env["client"].post(f"{API}/profiles/{env['p'].id}/{path}", headers=env["h"],
                              files={"file": (name, data)}, data=form)


def _import(env: dict[str, Any]) -> dict[str, Any]:
    r = env["client"].post(f"{API}/profiles/{env['p'].id}/import/connections", headers=env["h"],
                           files={"file": ("Connections.csv", CSV.encode())})
    assert r.status_code == 200, r.text
    return r.json()["summary"]


def _network(env: dict[str, Any]) -> list[Contact]:
    db = env["db"]
    db.expire_all()
    return list(db.exec(select(Contact).where(Contact.profile_id == env["p"].id, Contact.origin == "linkedin")
                        .order_by(Contact.name)))


def test_preview_of_a_csv_saves_nothing(env: dict[str, Any]) -> None:
    r = _upload(env, "import", "Connections.csv", CSV.encode())
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["format"] == "linkedin" and out["items"] == []
    conn = out["connections"]
    assert (conn["total"], conn["importable"], conn["with_email"], conn["missing"]) == (3, 2, 1, [])
    assert conn["in_known_companies"] == 1  # Giulia lavora alla «Ditta Finta» dell'annuncio
    assert [s["last_name"] for s in conn["sample"]] == ["Verdi", "Neri"]
    assert _network(env) == []
    other = _upload(env, "import", "spese.csv", b"Data,Importo\n2026-01-01,10\n")
    assert other.status_code == 422 and "Connections.csv" in other.json()["detail"]


def test_preview_says_what_is_missing_also_when_columns_are_empty(env: dict[str, Any]) -> None:
    """Colonne presenti ma vuote in ogni riga (export dopo il 20/12): l'anteprima lo dice come per quelle assenti."""
    empty = ("First Name,Last Name,URL,Email Address,Company,Position,Connected On\n"
             "Giulia,Verdi,https://www.linkedin.com/in/gv-finta,,,,05 Dec 2026\n")
    conn = _upload(env, "import", "Connections.csv", empty.encode()).json()["connections"]
    assert conn["missing"] == ["Company", "Position", "Email Address"] and conn["importable"] == 1
    no_columns = _upload(env, "import", "Connections.csv", b"First Name,Last Name,URL\nA,B,https://x.it\n").json()
    assert no_columns["connections"]["missing"] == ["Company", "Position", "Email Address"]


def test_preview_of_the_archive_shows_profile_and_connections(env: dict[str, Any]) -> None:
    def zipped(**files: str) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name, text in files.items():
                z.writestr(name, text)
        return buf.getvalue()

    profile = "First Name,Last Name,Headline\nLuca,Finto,Magazziniere\n"
    full = _upload(env, "import", "archivio.zip", zipped(**{"Profile.csv": profile, "Skills.csv": "Name\nMuletto\n",
                                                            "Connections.csv": CSV})).json()
    assert full["items"] and full["connections"]["total"] == 3
    only = _upload(env, "import", "connessioni.zip", zipped(**{"Connections.csv": CSV})).json()
    assert only["items"] == [] and only["connections"]["importable"] == 2
    old = _upload(env, "import", "archivio.zip", zipped(**{"Profile.csv": profile, "Skills.csv": "Name\nMuletto\n"}))
    assert old.status_code == 200 and old.json()["connections"] is None  # senza connessioni: come prima
    broken = _upload(env, "import", "archivio.zip", zipped(**{"Profile.csv": profile, "Skills.csv": "Name\nX\n",
                                                              "Connections.csv": ""})).json()
    assert broken["items"] and broken["connections"] is None and "Connections.csv è vuoto" in broken["notes"]


def test_import_writes_hidden_network_and_list_shows_it_only_on_request(env: dict[str, Any]) -> None:
    client, h, p = env["client"], env["h"], env["p"]
    upsert_contact(env["db"], p.id, ContactIn(name="Anna Bianchi", email="anna@finto.it"), LinkIn(origin="manuale"))
    assert _import(env) == {"created": 2, "merged": 0, "skipped": 1, "out_of_scope": 0}
    size = client.get(f"{API}/profiles/{p.id}/address-book/linkedin", headers=h).json()
    assert size == {"count": 2}  # per lo stato vuoto e l'interruttore della rubrica
    plain = client.get(f"{API}/profiles/{p.id}/address-book", headers=h).json()
    assert [r["title"] for r in plain] == ["Anna Bianchi"]
    every = client.get(f"{API}/profiles/{p.id}/address-book", headers=h, params={"rete_linkedin": True}).json()
    assert {r["title"]: r["origin"] for r in every} == {"Anna Bianchi": "manuale", "Giulia Verdi": "linkedin",
                                                        "Paolo Neri": "linkedin"}
    again = _import(env)  # stesso file: nessun doppione
    assert (again["created"], again["merged"]) == (0, 2)
    scoped = _upload(env, "import/connections", "Connections.csv", CSV.encode(), scope="known_companies")
    assert scoped.json()["summary"] == {"created": 0, "merged": 1, "skipped": 1, "out_of_scope": 1}


def test_remove_network_and_other_users(env: dict[str, Any], normal_user_token_headers: dict[str, str]) -> None:
    client, p = env["client"], env["p"]
    _import(env)
    for method, path in (("post", "import/connections"), ("delete", "address-book/linkedin"),
                         ("get", "address-book/linkedin")):
        kwargs = {"files": {"file": ("Connections.csv", CSV.encode())}} if method == "post" else {}
        r = getattr(client, method)(f"{API}/profiles/{p.id}/{path}", headers=normal_user_token_headers, **kwargs)
        assert r.status_code == 404
    assert len(_network(env)) == 2
    r = client.delete(f"{API}/profiles/{p.id}/address-book/linkedin", headers=env["h"])
    assert r.status_code == 200 and "2" in r.json()["message"]
    assert _network(env) == []
    assert client.get(f"{API}/profiles/{p.id}/address-book/linkedin", headers=env["h"]).json() == {"count": 0}


def test_network_contact_known_here_and_editable_without_email(env: dict[str, Any]) -> None:
    client, h, p, job = env["client"], env["h"], env["p"], env["job"]
    _import(env)
    known = client.get(f"{API}/profiles/{p.id}/jobs/{job.id}/known-contacts", headers=h).json()
    assert [(k["title"], k["origin"], k["email"], k["linkedin_url"]) for k in known] == [
        ("Giulia Verdi", "linkedin", None, "https://www.linkedin.com/in/giulia-verdi-finta")]
    giulia = _network(env)[0]
    ok = client.patch(f"{API}/contacts/{giulia.id}", headers=h, json={"notes": "Ex collega", "tie_strength": 2})
    assert ok.status_code == 200, ok.text
    empty = client.patch(f"{API}/contacts/{giulia.id}", headers=h, json={"linkedin_url": "", "company_name": ""})
    assert empty.status_code == 422 and "LinkedIn" in empty.json()["detail"]
    detail = client.get(f"{API}/contacts/{giulia.id}", headers=h).json()
    assert detail["blocked_reason"] is None


def test_referral_payload_never_has_name_or_email_of_the_contact(env: dict[str, Any]) -> None:
    client, h, job = env["client"], env["h"], env["job"]
    _import(env)
    giulia = _network(env)[0]
    r = client.post(f"{API}/contacts/{giulia.id}/referral-draft", headers=h, json={"job_id": str(job.id)})
    assert r.status_code == 200, r.text
    assert r.json()["text"].startswith("Gentile Giulia Verdi,")  # il saluto si aggiunge in locale
    sent = env["fake"].sent_text()
    assert "Giulia" not in sent and "Verdi" not in sent and "giulia-verdi-finta" not in sent
    assert "Ditta Finta" in sent and "Magazziniera" in sent  # azienda e ruolo: voluti, il capo ha scelto il contatto


def test_free_reason_citing_the_contact_goes_out_masked(env: dict[str, Any]) -> None:
    client, h = env["client"], env["h"]
    _import(env)
    paolo = _network(env)[1]
    motivo = "ho conosciuto paolo neri al corso, scrivo anche a paolo@finto.it"
    r = client.post(f"{API}/contacts/{paolo.id}/draft", headers=h, json={"motivo": motivo})
    assert r.status_code == 200, r.text
    sent = env["fake"].sent_text().lower()
    assert "paolo" not in sent and "neri" not in sent and "paolo@finto.it" not in sent
    assert "<nome_" in sent and "al corso" in sent


@pytest.mark.parametrize("path", ["draft", "referral-draft"])
def test_role_and_company_from_the_csv_are_sanitized(env: dict[str, Any], path: str) -> None:
    """Testo di terzi: niente caratteri invisibili verso l'AI."""
    client, h, db, job = env["client"], env["h"], env["db"], env["job"]
    _import(env)
    giulia = _network(env)[0]
    giulia.role, giulia.company_name = "Magaz\u200bziniera", "Aziendac\u202eorta"
    job.data = {"title": "Magazziniere"}  # l'azienda della segnalazione viene dal contatto
    db.add_all([giulia, job])
    db.commit()
    body = {"motivo": "saluto"} if path == "draft" else {"job_id": str(job.id)}
    r = client.post(f"{API}/contacts/{giulia.id}/{path}", headers=h, json=body)
    assert r.status_code == 200, r.text
    sent = env["fake"].sent_text()
    assert "Magazziniera" in sent and "Aziendacorta" in sent


def test_do_not_contact_blocks_a_contact_without_email(env: dict[str, Any]) -> None:
    client, h, job, db = env["client"], env["h"], env["job"], env["db"]
    _import(env)
    giulia = _network(env)[0]
    giulia.status = "do_not_contact"
    db.add(giulia)
    db.commit()
    r = client.post(f"{API}/contacts/{giulia.id}/referral-draft", headers=h, json={"job_id": str(job.id)})
    assert r.status_code == 409 and env["fake"].calls == []
    assert client.get(f"{API}/contacts/{giulia.id}", headers=h).json()["blocked_reason"]
    mail = client.post(f"{API}/contacts/{giulia.id}/email", headers=h, json={"body": "Ciao"})
    assert mail.status_code == 409


def test_empty_profile_imports_and_drafts(env: dict[str, Any]) -> None:
    """Profilo senza scheda né recapiti: l'import e la bozza funzionano lo stesso."""
    client, h, db = env["client"], env["h"], env["db"]
    empty = Profile(owner_id=env["p"].owner_id, name="")
    db.add(empty)
    db.commit()
    r = client.post(f"{API}/profiles/{empty.id}/import/connections", headers=h,
                    files={"file": ("Connections.csv", CSV.encode())})
    assert r.status_code == 200 and r.json()["summary"]["created"] == 2
    paolo = db.exec(select(Contact).where(Contact.profile_id == empty.id, Contact.name == "Paolo Neri")).one()
    draft = client.post(f"{API}/contacts/{paolo.id}/draft", headers=h, json={"motivo": ""})
    assert draft.status_code == 200, draft.text


def test_merge_with_a_manual_contact_makes_it_visible(env: dict[str, Any]) -> None:
    db, p = env["db"], env["p"]
    _import(env)
    giulia = _network(env)[0]
    manual = upsert_contact(db, p.id, ContactIn(name="G. Verdi", phone="333 1112233"), LinkIn(origin="manuale"))
    kept = merge(db, giulia, manual)
    assert kept.origin == "manuale" and kept.phone == "+393331112233"


def test_network_contact_found_elsewhere_stays_manual_after_remove_without_linkedin_only_fields(
        env: dict[str, Any]) -> None:
    from searchjob.contacts.models import ContactLink

    db, p = env["db"], env["p"]
    _import(env)
    paolo = next(c for c in _network(env) if c.name == "Paolo Neri")
    found = upsert_contact(db, p.id, ContactIn(email="paolo@finto.it", phone="333 1112233"), LinkIn(origin="annuncio"))
    assert found.id == paolo.id and found.origin == "manuale" and found.role == "Autista"
    r = env["client"].delete(f"{API}/profiles/{p.id}/address-book/linkedin", headers=env["h"])
    assert r.status_code == 200
    db.expire_all()
    kept = db.get(Contact, paolo.id)
    assert kept is not None and kept.origin == "manuale" and kept.phone == "+393331112233"
    assert kept.email == "paolo@finto.it" and kept.name == "Paolo Neri"
    assert kept.role is None and kept.linkedin_url is None and kept.company_name is None  # solo della rete: via
    origins = {link.origin for link in db.exec(select(ContactLink).where(ContactLink.contact_id == paolo.id))}
    assert origins == {"annuncio", "linkedin"}  # la provenienza resta visibile
    assert len(_network(env)) == 0
