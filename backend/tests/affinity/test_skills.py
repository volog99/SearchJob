"""Competenze ESCO citate negli annunci (spec funzioni utili §2.3): tutto in locale, file ESCO finti."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, delete, select

from searchjob.affinity import model, skills
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.jobs import esco
from searchjob.jobs.models import Job
from searchjob.profiles.models import Profile
from tests.fakes.fake_encoder import fake_encode

SKILLS_CSV = """conceptUri,preferredLabel,altLabels
urn:muletto,utilizzare carrelli elevatori,patentino muletto
urn:excel,Microsoft Excel,fogli elettronici
urn:cucina,preparare pietanze,
"""


@pytest.fixture()
def esco_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    folder = tmp_path / "esco"
    folder.mkdir()
    (folder / "skills_it.csv").write_text(SKILLS_CSV, encoding="utf-8")
    monkeypatch.setattr(esco, "ESCO_DIR", folder)
    model.set_encoder(fake_encode)
    skills.clear_cache()
    yield folder
    model.set_encoder(None)
    skills.clear_cache()


@pytest.fixture()
def clean_tasks(db: Session) -> Iterator[None]:
    def wipe() -> None:
        db.exec(delete(tasks.Task).where(col(tasks.Task.kind) == skills.KIND))  # type: ignore[call-overload]
        db.commit()

    wipe()
    yield
    wipe()


def _profile(db: Session, sheet: dict[str, Any] | None = None) -> Profile:
    from searchjob.models import User

    user = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=user.id, name=f"finto-{uuid.uuid4().hex[:12]}", sheet=sheet or {})
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def _job(db: Session, profile: Profile, requirements: list[str], description: str = "", days: int = 1,
         code: str | None = None) -> None:
    db.add(Job(profile_id=profile.id, data={"title": "Magazziniere", "requirements": requirements,
                                            "description": description},
               created_at=datetime.now(UTC) - timedelta(days=days), occupation_code=code))
    db.commit()


def _queued() -> int:
    with Session(tasks._engine()) as s:
        return len(s.exec(select(tasks.Task).where(tasks.Task.kind == skills.KIND)).all())


@pytest.mark.usefixtures("esco_dir", "clean_tasks")
def test_vectors_are_built_in_background_once_and_follow_the_files(esco_dir: Path) -> None:
    assert skills.skills_in("utilizzare carrelli elevatori") == []  # non pronti: si mettono in coda
    assert skills.skills_in("utilizzare carrelli elevatori") == []
    with Session(tasks._engine()) as s:
        assert len(s.exec(select(tasks.Task).where(tasks.Task.kind == skills.KIND)).all()) == 1
    tasks.run_pending(ignore_schedule=True, lane="background")
    hits = skills.skills_in("Richiesto: patentino muletto; gradito Microsoft Excel.")
    assert {(h.uri, h.label) for h in hits} == {("urn:muletto", "utilizzare carrelli elevatori"),
                                                ("urn:excel", "Microsoft Excel")}
    first = [p.name for p in (esco_dir / "vectors").iterdir()]
    assert len(first) == 1
    (esco_dir / "skills_it.csv").write_text(SKILLS_CSV + "urn:nuova,guidare furgoni,\n", encoding="utf-8")
    assert skills.skills_in("guidare furgoni") == []  # file cambiati: vettori da ricalcolare
    skills.build_vectors()
    assert [h.uri for h in skills.skills_in("guidare furgoni")] == ["urn:nuova"]
    second = [p.name for p in (esco_dir / "vectors").iterdir()]
    assert len(second) == 1 and second != first  # la cartella vecchia va via


@pytest.mark.parametrize(("cosine", "cited"), [(0.549, False), (0.55, True), (0.551, True)])
@pytest.mark.usefixtures("esco_dir")
def test_threshold_at_the_edges(cosine: float, cited: bool) -> None:
    def encode(texts: list[str]) -> np.ndarray:
        rows = {"frase annuncio": [cosine, (1 - cosine**2) ** 0.5, 0.0], "utilizzare carrelli elevatori": [1, 0, 0]}
        return np.array([rows.get(t, [0, 0, 1]) for t in texts], dtype=np.float32)

    model.set_encoder(encode)
    skills.build_vectors()
    assert [h.uri for h in skills.skills_in("frase annuncio")] == (["urn:muletto"] if cited else [])


@pytest.mark.usefixtures("esco_dir")
def test_demand_counts_ads_and_marks_what_the_profile_has(db: Session) -> None:
    skills.build_vectors()
    sheet = {"attestati": [{"nome": "Patentino muletto"}], "skills": [{"name": "Cucito"}]}
    profile = _profile(db, sheet)
    _job(db, profile, ["patentino muletto", "Microsoft Excel"])
    _job(db, profile, [], "Cerchiamo persona. Microsoft Excel; Microsoft Excel")  # una volta per annuncio
    _job(db, profile, ["preparare pietanze"], days=90)  # troppo vecchio
    out = skills.skill_demand(db, profile)
    assert [(d.uri, d.count, d.have, d.course_query) for d in out] == [
        ("urn:excel", 2, False, "Microsoft Excel"),
        ("urn:muletto", 1, True, "utilizzare carrelli elevatori"),
    ]
    assert out[0].score >= skills.threshold()
    assert [d.uri for d in skills.skill_demand(db, profile, days=120)][-1] in {"urn:muletto", "urn:cucina"}


@pytest.mark.usefixtures("esco_dir")
def test_empty_profile_and_no_ads(db: Session) -> None:
    skills.build_vectors()
    profile = _profile(db)
    profile.sheet = None  # type: ignore[assignment]
    assert skills.skill_demand(db, profile) == []
    assert skills.demand_view(db, profile).status == "ok"
    _job(db, profile, ["Microsoft Excel"])
    assert [d.have for d in skills.skill_demand(db, profile)] == [False]


@pytest.mark.usefixtures("clean_tasks")
def test_without_esco_or_model_empty_list_and_a_notice(db: Session, esco_dir: Path) -> None:
    profile = _profile(db)
    _job(db, profile, ["Microsoft Excel"])
    model.set_encoder(None)
    if not model.available():  # sul PC di sviluppo il modello vero può esserci
        view = skills.demand_view(db, profile)
        assert view.status == "no_model" and "modello" in view.message and skills.skill_demand(db, profile) == []
    model.set_encoder(fake_encode)
    (esco_dir / "skills_it.csv").unlink()
    view = skills.demand_view(db, profile)
    assert view.status == "no_esco" and "ESCO" in view.message and view.items == []
    assert skills.skill_demand(db, profile) == [] and skills.skills_in("Microsoft Excel") == []


@pytest.mark.usefixtures("esco_dir", "clean_tasks")
def test_api_prepares_then_answers(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    profile = _profile(db)
    _job(db, profile, ["Microsoft Excel"])
    url = f"{settings.API_V1_STR}/profiles/{profile.id}/skill-demand"
    first = client.get(url, headers=superuser_token_headers).json()
    assert first["status"] == "todo" and first["items"] == [] and first["message"]
    assert _queued() == 0  # la GET non scrive (regole 68 e 110)
    assert client.post(f"{url}/prepare", headers=superuser_token_headers).json()["status"] == "preparing"
    assert client.post(f"{url}/prepare", headers=superuser_token_headers).json()["status"] == "preparing"
    assert _queued() == 1
    tasks.run_pending(ignore_schedule=True, lane="background")
    second = client.get(url, headers=superuser_token_headers).json()
    assert second["status"] == "ok" and [i["label"] for i in second["items"]] == ["Microsoft Excel"]
    assert client.get(f"{settings.API_V1_STR}/profiles/{uuid.uuid4()}/skill-demand",
                      headers=superuser_token_headers).status_code == 404


@pytest.mark.usefixtures("esco_dir", "clean_tasks")
def test_many_new_ads_are_read_in_background(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    skills.build_vectors()
    monkeypatch.setattr(skills, "MAX_INLINE", 1)
    profile = _profile(db)
    _job(db, profile, ["Microsoft Excel"])
    _job(db, profile, ["patentino muletto"])
    assert skills.demand_view(db, profile).status == "todo"
    assert skills.prepare(db, profile).status == "preparing"
    tasks.run_pending(ignore_schedule=True, lane="background")
    assert skills.demand_view(db, profile).status == "ok"


@pytest.mark.usefixtures("esco_dir", "clean_tasks")
def test_failed_preparation_is_said_in_italian_and_not_repeated(db: Session) -> None:
    def broken(texts: list[str]) -> np.ndarray:
        raise RuntimeError("guasto finto")

    model.set_encoder(broken)
    profile = _profile(db)
    _job(db, profile, ["Microsoft Excel"])
    assert skills.prepare(db, profile).status == "preparing"
    for _ in range(tasks.MAX_ATTEMPTS):
        tasks.run_pending(ignore_schedule=True, lane="background")
    view = skills.demand_view(db, profile)
    assert view.status == "error" and "RuntimeError" not in view.message and view.items == []
    assert skills.skills_in("Microsoft Excel") == [] and _queued() == 1  # da sola non riparte per un'ora
    model.set_encoder(fake_encode)
    assert skills.prepare(db, profile).status == "preparing"  # «Riprova» sblocca l'attesa
    tasks.run_pending(ignore_schedule=True, lane="background")
    assert skills.demand_view(db, profile).status == "ok"


@pytest.mark.usefixtures("esco_dir")
def test_only_the_ads_of_the_profile_occupation_when_there_are(esco_dir: Path, db: Session) -> None:
    (esco_dir / "occupations_it.csv").write_text(
        "conceptUri,preferredLabel,altLabels,iscoGroup\nurn:mag,magazziniere,,4321\n", encoding="utf-8")
    esco.load_index.cache_clear()
    try:
        skills.build_vectors()
        profile = _profile(db)
        profile.preferences = {"roles_wanted": ["Magazziniere"]}
        _job(db, profile, ["preparare pietanze"], code="urn:cuoco")
        view = skills.demand_view(db, profile)
        assert view.all_ads and [i.uri for i in view.items] == ["urn:cucina"]  # nessuno della mansione: tutti
        _job(db, profile, ["Microsoft Excel"], code="urn:mag")
        view = skills.demand_view(db, profile)
        assert not view.all_ads and [i.uri for i in view.items] == ["urn:excel"]
    finally:
        esco.load_index.cache_clear()


@pytest.mark.usefixtures("esco_dir")
def test_ads_read_once_even_after_a_restart(esco_dir: Path, db: Session) -> None:
    seen: list[str] = []

    def encode(texts: list[str]) -> np.ndarray:
        seen.extend(texts)
        return fake_encode(texts)

    model.set_encoder(encode)
    skills.build_vectors()
    profile = _profile(db)
    _job(db, profile, ["patentino muletto urgentissimo"])
    first = skills.skill_demand(db, profile)
    saved = list((esco_dir / "vectors").glob("*/annunci-*.json"))
    assert len(saved) == 1 and "urgentissimo" not in saved[0].read_text(encoding="utf-8")
    skills.clear_cache()  # come dopo un riavvio
    seen.clear()
    assert skills.skill_demand(db, profile) == first and "patentino muletto urgentissimo" not in seen
    saved[0].write_text("{rotto", encoding="utf-8")
    skills.clear_cache()
    assert skills.skill_demand(db, profile) == first  # file rovinato: si rilegge


@pytest.mark.parametrize("content", ["conceptUri;preferredLabel;altLabels\nurn:x;cucire;\n",
                                     "conceptUri,preferredLabel,altLabels\n"])
@pytest.mark.usefixtures("clean_tasks")
def test_skills_file_without_labels_never_queues_work(content: str, esco_dir: Path, db: Session) -> None:
    (esco_dir / "skills_it.csv").write_text(content, encoding="utf-8")
    profile = _profile(db)
    _job(db, profile, ["cucire"])
    view = skills.demand_view(db, profile)
    assert view.status == "no_esco" and "ESCO" in view.message
    assert skills.prepare(db, profile).status == "no_esco"
    assert skills.skills_in("cucire") == [] and skills.skill_demand(db, profile) == [] and _queued() == 0


@pytest.mark.usefixtures("esco_dir")
def test_vectors_leave_memory_with_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    skills.build_vectors()
    skills.skills_in("Microsoft Excel")
    assert skills._load.cache_info().currsize == 1
    monkeypatch.setattr(model, "_loaded", object())
    monkeypatch.setattr(model, "_last_used", -1e9)
    model.release_idle()
    assert skills._load.cache_info().currsize == 0
