"""Gestione dei profili: riepilogo, conferma col nome, ultimo profilo, lavori in corso, file su disco (M3)."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.contacts.models import Contact
from searchjob.core import files, tasks
from searchjob.core.config import settings
from searchjob.documents.models import Document
from searchjob.jobs.models import Job
from tests.utils.user import create_random_user, user_authentication_headers
from tests.utils.utils import random_lower_string

URL = f"{settings.API_V1_STR}/profiles"


def _headers(client: TestClient, db: Session) -> dict[str, str]:
    from searchjob import crud
    from searchjob.models import UserUpdate

    password = random_lower_string()
    user = create_random_user(db)
    crud.update_user(session=db, db_user=user, user_in=UserUpdate(password=password))
    return user_authentication_headers(client=client, email=user.email, password=password)


def _new(client: TestClient, h: dict[str, str], name: str) -> str:
    r = client.post(URL + "/", json={"name": name}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _fill(db: Session, pid: str) -> list[uuid.UUID]:
    """2 annunci, 1 candidatura, 1 documento, 3 contatti finti; restituisce l'id della candidatura."""
    p = uuid.UUID(pid)
    jobs = [Job(profile_id=p, data={"title": f"Finto {i}"}) for i in range(2)]
    db.add_all(jobs)
    db.flush()
    app = Application(profile_id=p, job_id=jobs[0].id)
    db.add(app)
    db.add(Document(profile_id=p, sha256=uuid.uuid4().hex, original_name="cv-finto.pdf", storage_path=f"{pid}/x.pdf"))
    db.add_all([Contact(profile_id=p, email=f"finto{i}@example.com") for i in range(3)])
    db.commit()
    return [app.id]


@pytest.fixture
def tmp_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    return tmp_path


def test_delete_summary_counts(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Pieno")
    _fill(db, pid)
    r = client.get(f"{URL}/{pid}/delete-summary", headers=h)
    assert r.status_code == 200
    assert r.json() == {"jobs": 2, "applications": 1, "documents": 1, "contacts": 3}


def test_delete_summary_empty_profile(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Vuoto")
    assert client.get(f"{URL}/{pid}/delete-summary", headers=h).json() == {
        "jobs": 0, "applications": 0, "documents": 0, "contacts": 0}


def test_other_user_gets_404(client: TestClient, db: Session) -> None:
    owner, other = _headers(client, db), _headers(client, db)
    pid = _new(client, owner, "Mio")
    _new(client, owner, "Secondo")
    _new(client, other, "Suo")
    assert client.get(f"{URL}/{pid}/delete-summary", headers=other).status_code == 404
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Mio"}, headers=other).status_code == 404
    assert client.patch(f"{URL}/{pid}", json={"name": "Rubato"}, headers=other).status_code == 404
    assert client.get(f"{URL}/{pid}", headers=owner).json()["name"] == "Mio"


def test_delete_requires_confirm_with_same_name(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Lavoro Estivo")
    _new(client, h, "Altro")
    assert client.delete(f"{URL}/{pid}", headers=h).status_code == 422
    r = client.delete(f"{URL}/{pid}", params={"confirm": "Lavoro"}, headers=h)
    assert r.status_code == 422 and r.json()["detail"] == "Il nome non coincide"
    r = client.delete(f"{URL}/{pid}", params={"confirm": "  lavoro estivo "}, headers=h)
    assert r.status_code == 200
    assert client.get(f"{URL}/{pid}", headers=h).status_code == 404
    # doppio clic: il secondo DELETE trova il profilo già eliminato
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Lavoro Estivo"}, headers=h).status_code == 404


def test_cannot_delete_only_profile(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Unico")
    r = client.delete(f"{URL}/{pid}", params={"confirm": "Unico"}, headers=h)
    assert r.status_code == 409
    assert r.json()["detail"] == "È il tuo unico profilo: creane un altro prima di eliminarlo"
    assert client.get(f"{URL}/{pid}", headers=h).status_code == 200


def test_empty_name_profile_confirmed_with_placeholder(client: TestClient, db: Session) -> None:
    from searchjob.profiles.models import Profile

    h = _headers(client, db)
    pid = _new(client, h, "Da svuotare")
    _new(client, h, "Resta")
    p = db.get(Profile, uuid.UUID(pid))
    assert p is not None
    p.name = ""  # dato vecchio senza nome
    db.add(p)
    db.commit()
    assert client.delete(f"{URL}/{pid}", params={"confirm": "profilo senza nome"}, headers=h).status_code == 200


def test_running_task_blocks_and_queued_are_removed(client: TestClient, db: Session, tmp_files: Path) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Occupato")
    keep = _new(client, h, "Altro profilo")
    app_id = _fill(db, pid)[0]
    doc = db.exec(select(Document).where(Document.profile_id == uuid.UUID(pid))).one()
    running = tasks.Task(kind="search.run", payload={"profile_id": pid}, status="running")
    db.add(running)
    db.commit()
    r = client.delete(f"{URL}/{pid}", params={"confirm": "Occupato"}, headers=h)
    assert r.status_code == 409
    assert r.json()["detail"] == "C'è un lavoro in corso su questo profilo: riprova tra qualche minuto"

    running.status = "done"
    queued = [tasks.Task(kind="search.run", payload={"profile_id": pid}),
              tasks.Task(kind="document.extract", payload={"document_id": str(doc.id)}),
              tasks.Task(kind="interview.prep", payload={"application_id": str(app_id)})]
    other = tasks.Task(kind="search.run", payload={"profile_id": keep})
    db.add_all([running, *queued, other])
    db.commit()
    ids = [t.id for t in queued]
    other_id = other.id
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Occupato"}, headers=h).status_code == 200
    db.expire_all()
    assert all(db.get(tasks.Task, i) is None for i in ids)
    assert db.get(tasks.Task, other_id) is not None
    db.delete(db.get(tasks.Task, other_id))
    db.commit()


def test_running_document_task_blocks(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Doc in corso")
    _new(client, h, "Altro")
    _fill(db, pid)
    doc = db.exec(select(Document).where(Document.profile_id == uuid.UUID(pid))).one()
    t = tasks.Task(kind="document.extract", payload={"document_id": str(doc.id)}, status="running")
    db.add(t)
    db.commit()
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Doc in corso"}, headers=h).status_code == 409
    t.status = "done"
    db.add(t)
    db.commit()


def test_delete_removes_profile_files_only(client: TestClient, db: Session, tmp_files: Path) -> None:
    h = _headers(client, db)
    pid = _new(client, h, "Con file")
    keep = _new(client, h, "Tengo")
    app_id = _fill(db, pid)[0]
    keep_app = _fill(db, keep)[0]
    for rel in (f"{pid}/a.pdf", f"forms/{app_id}/cv.pdf", f"screenshots/{app_id}/1.png",
                f"{keep}/b.pdf", f"forms/{keep_app}/cv.pdf", f"screenshots/{keep_app}/1.png"):
        files.save_file(rel, b"finto", encrypted=False)
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Con file"}, headers=h).status_code == 200
    assert not (tmp_files / pid).exists()
    assert not (tmp_files / "forms" / str(app_id)).exists()
    assert not (tmp_files / "screenshots" / str(app_id)).exists()
    assert (tmp_files / keep / "b.pdf").exists()
    assert (tmp_files / "forms" / str(keep_app) / "cv.pdf").exists()
    assert (tmp_files / "screenshots" / str(keep_app) / "1.png").exists()


def test_delete_dir_stays_inside_files_dir(tmp_files: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    outside = tmp_path_factory.mktemp("fuori")
    (outside / "vero.txt").write_text("non toccare")
    for bad in ("", ".", "..", "../fuori", str(outside), f"x/../../{outside.name}"):
        with pytest.raises(ValueError):
            files.delete_dir(bad)
    assert (outside / "vero.txt").exists()
    files.delete_dir("non-esiste")  # cartella mancante: nessun errore
    files.save_file("dentro/f.txt", b"x", encrypted=False)
    files.delete_dir("dentro")
    assert not (tmp_files / "dentro").exists() and tmp_files.exists()


def _raw_source(db: Session, pid: str, raw_dir: Path) -> uuid.UUID:
    """Fonte finta con i dati grezzi di una pagina resa (spec js-formati §6)."""
    from searchjob.jobs import rawdata, render
    from searchjob.jobs.models import Source

    src = Source(profile_id=uuid.UUID(pid), kind="recipe_page", name="Ditta Finta", config={"serve_js": True})
    db.add(src)
    db.commit()
    rawdata.RawRun(src.id).add("https://ditta-finta.it/lavora", render.Rendered(html="<p>Magazziniere</p>")).flush()
    assert (raw_dir / src.id.hex).is_dir()
    return src.id


@pytest.fixture
def raw_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from searchjob.jobs import rawdata

    monkeypatch.setattr(rawdata, "RAW_DIR", tmp_path / "grezzi")
    return tmp_path / "grezzi"


def test_delete_profile_removes_its_raw_data(client: TestClient, db: Session, tmp_files: Path, raw_dir: Path) -> None:
    h = _headers(client, db)
    pid, keep = _new(client, h, "Con dati grezzi"), _new(client, h, "Resta")
    gone, kept = _raw_source(db, pid, raw_dir), _raw_source(db, keep, raw_dir)
    assert client.delete(f"{URL}/{pid}", params={"confirm": "Con dati grezzi"}, headers=h).status_code == 200
    assert not (raw_dir / gone.hex).exists() and (raw_dir / kept.hex).is_dir()


def test_delete_user_removes_raw_data_of_all_profiles(client: TestClient, db: Session, tmp_files: Path,
                                                      raw_dir: Path) -> None:
    h, other = _headers(client, db), _headers(client, db)
    mine = [_raw_source(db, _new(client, h, name), raw_dir) for name in ("Primo", "Secondo")]
    theirs = _raw_source(db, _new(client, other, "Altrui"), raw_dir)
    assert client.delete(f"{settings.API_V1_STR}/users/me", headers=h).status_code == 200
    assert not any((raw_dir / sid.hex).exists() for sid in mine) and (raw_dir / theirs.hex).is_dir()


def test_duplicate_names_rejected_case_insensitive(client: TestClient, db: Session) -> None:
    h, other = _headers(client, db), _headers(client, db)
    _new(client, h, "Estate")
    r = client.post(URL + "/", json={"name": "  ESTATE "}, headers=h)
    assert r.status_code == 409 and r.json()["detail"] == "Hai già un profilo con questo nome"
    _new(client, other, "Estate")  # un altro utente può usare lo stesso nome
    pid = _new(client, h, "Inverno")
    assert client.patch(f"{URL}/{pid}", json={"name": "estate"}, headers=h).status_code == 409
    r = client.patch(f"{URL}/{pid}", json={"name": "  INVERNO  "}, headers=h)  # stesso profilo: si può
    assert r.status_code == 200 and r.json()["name"] == "INVERNO"


def test_names_trimmed_and_empty_rejected(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    assert client.post(URL + "/", json={"name": "   "}, headers=h).status_code == 422
    pid = _new(client, h, "  Spazi  ")
    assert client.get(f"{URL}/{pid}", headers=h).json()["name"] == "Spazi"
    assert client.patch(f"{URL}/{pid}", json={"name": " "}, headers=h).status_code == 422
    assert client.patch(f"{URL}/{pid}", json={"apply_mode": "approvazione"}, headers=h).status_code == 200
