import json
import uuid
from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core.vault import Secret, vault
from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.protected import protected_marker
from searchjob.jobs.score import score_batch, score_job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.protected import get_category, set_category
from searchjob.profiles.sheet import Sheet
from tests.fakes.fake_provider import FakeProvider


@pytest.mark.parametrize(("text", "expected"), [
    ("Posizione riservata agli iscritti alle categorie protette ai sensi dell'art. 1 L. 68/99", "art1"),
    ("Annuncio riservato a categorie protette (art. 18, legge 68/1999)", "art18"),
    ("Ricerca rivolta ad appartenenti alle categorie protette - L. 68/99 art.18 comma 2", "art18"),
    ("Selezione aperta anche a categorie protette", "generic"),
    ("Riservato L. 68/99", "generic"),
    ("Ai sensi dell'art. 18 dello Statuto dei lavoratori (L. 300/70)", None),
    ("Formazione sicurezza D.Lgs. 81/08, art. 18 e art. 37", None),
    ("Informativa ex art. 13 GDPR e L. 903/77 sulla parità; art. 1 del contratto", None),
    ("", None),
])
def test_markers_and_false_positives(text: str, expected: str | None) -> None:
    assert protected_marker(text) == expected


def test_article_far_from_law_does_not_count() -> None:
    text = "Art. 18: " + "x" * 120 + " aperta anche a categorie protette"
    assert protected_marker(text) == "generic"


POSTING = JobPosting(title="Impiegato amministrativo", company="Ditta Finta",
                     description="Posizione riservata alle categorie protette, art. 1 L. 68/99")


def _labels(**kw: object) -> list[dict]:
    match = score_job(Profile(owner_id=uuid.uuid4(), name="x"), uuid.uuid4(), POSTING, ai_fit=60, pros=[], gaps=[], scam_flags=[],
                      now=datetime(2026, 11, 9, tzinfo=UTC), **kw)  # type: ignore[arg-type]
    return [lbl for lbl in match.labels if lbl["kind"] == "protetti"]


def test_bonus_only_when_category_given() -> None:
    assert _labels() == [{"kind": "protetti", "text": "Riservato L. 68/99 (art. 1)", "malus": 0}]
    assert _labels(protected="non_indicato") == _labels()  # come il campo vuoto: né bonus né avvisi
    assert _labels(protected="art1") == [{"kind": "protetti", "text": "Riservato L. 68/99 (art. 1): fa per te",
                                         "malus": -10}]
    [other] = _labels(protected="art18")
    assert "non compatibile" in other["text"] and other["malus"] == 0


# --- dato cifrato e mai al provider ------------------------------------------------------------------------

@pytest.fixture
def unlocked() -> Generator[None]:
    vault.reset()
    vault.setup("password-test")
    yield
    vault.reset()


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"L68 {uuid.uuid4().hex[:12]}",
                sheet={"basics": {"name": "Mario Finto"}, "categorieProtette": True})  # dato vecchio in chiaro
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def test_encrypted_in_database(db: Session, profile: Profile, unlocked: None) -> None:
    set_category(profile.id, "art18")
    assert get_category(profile.id) == "art18"
    rows = db.exec(select(Secret)).all()
    assert rows and all(b"art18" not in r.blob for r in rows)
    set_category(profile.id, None)
    assert get_category(profile.id) is None


def test_locked_vault_means_no_category(profile: Profile) -> None:
    vault.lock()
    assert get_category(profile.id) is None


def test_never_in_provider_payload(db: Session, profile: Profile, unlocked: None,
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    set_category(profile.id, "art1")
    assert "categorieProtette" not in Sheet.model_validate(profile.sheet).model_dump()
    job = Job(profile_id=profile.id, source="manuale", data={"title": "Magazziniere", "description": "Turni"})
    db.add(job)
    db.commit()
    fake = FakeProvider([json.dumps({"results": [{"id": "1", "fit": 70, "pros": [], "gaps": [], "scam_flags": []}]})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    score_batch(db, profile, [job])
    sent = json.dumps(fake.calls).lower()
    assert "art1" not in sent and "protett" not in sent and "68/99" not in sent


def test_api_locked_and_unlocked(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Api68 {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    url = f"{settings.API_V1_STR}/profiles/{p.id}/protected-category"
    vault.reset()
    try:
        r = client.put(url, headers=superuser_token_headers, json={"categoria": "art1"})
        assert r.status_code == 423
        vault.setup("password-test")
        r = client.put(url, headers=superuser_token_headers, json={"categoria": "art1"})
        assert r.status_code == 200 and r.json()["categoria"] == "art1"
        assert client.get(url, headers=superuser_token_headers).json() == {"categoria": "art1",
                                                                           "cassaforte_aperta": True}
    finally:
        vault.reset()


def test_profile_deletion_removes_category_and_translation(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                                           db: Session, unlocked: None) -> None:
    from searchjob.core.config import settings
    from searchjob.cv.models import CvTranslation

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Del {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    pid = p.id
    set_category(pid, "art1")
    key = uuid.uuid4().hex
    db.add(CvTranslation(source_hash=key, profile_id=p.id, sheet={"basics": {"name": "Mario Finto"}}))
    db.commit()
    db.add(Profile(owner_id=owner.id, name=f"Resta {uuid.uuid4().hex[:12]}"))  # non è l'unico profilo
    db.commit()
    assert client.delete(f"{settings.API_V1_STR}/profiles/{pid}", params={"confirm": p.name},
                         headers=superuser_token_headers).status_code == 200
    db.expire_all()
    assert get_category(pid) is None and db.get(CvTranslation, key) is None
