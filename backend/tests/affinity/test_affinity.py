"""Affinità in locale (T7, spec §5.2): vettori sul PC, annunci simili, doppioni, prefiltro; senza modello è spenta."""

import uuid
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.affinity import model
from searchjob.affinity.service import affinity_of, prefilter, refresh, similar
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_encoder import fake_encode

API = settings.API_V1_STR


@pytest.fixture
def encoder() -> Iterator[None]:
    model.set_encoder(fake_encode)
    yield
    model.set_encoder(None)


def _profile(db: Session, sheet: dict | None = None, prefs: dict | None = None) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Affinità {uuid.uuid4().hex[:12]}", sheet=sheet or {},
                preferences=prefs or {})
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, title: str, company: str = "Ditta Finta", description: str = "") -> Job:
    job = Job(profile_id=p.id, data={"title": title, "company": company, "description": description})
    db.add(job)
    db.commit()
    return job


def test_without_model_everything_is_off(db: Session) -> None:
    model.set_encoder(None)
    p = _profile(db)
    job = _job(db, p, "Magazziniere")
    assert refresh(db, p) == 0
    assert similar(db, job.id) == []
    assert affinity_of(db, p, [job.id]) == {}
    keep, low = prefilter(db, p, [job], threshold=50)
    assert keep == [job] and low == []


def test_similar_jobs_same_profile_only(db: Session, encoder: None) -> None:
    p, other = _profile(db), _profile(db)
    base = _job(db, p, "Magazziniere carrellista", description="muletto magazzino logistica turni")
    near = _job(db, p, "Addetto magazzino logistica", company="Altra Finta", description="muletto magazzino merci")
    far = _job(db, p, "Cuoco di linea", description="cucina ristorante piatti")
    _job(db, other, "Magazziniere carrellista", description="muletto magazzino logistica turni")
    refresh(db, p)
    refresh(db, other)
    out = similar(db, base.id)
    assert [r["id"] for r in out][:1] == [str(near.id)]
    assert str(far.id) not in [r["id"] for r in out[:1]]
    assert all(r["id"] != str(base.id) for r in out)
    assert len({r["id"] for r in out}) == len(out) and len(out) <= 2  # solo annunci del profilo


def test_duplicate_proposed_only_for_same_company(db: Session, encoder: None) -> None:
    p = _profile(db)
    a = _job(db, p, "Magazziniere carrellista", description="muletto magazzino logistica turni")
    _job(db, p, "Magazziniere carrellista", description="muletto magazzino logistica turni notte")
    _job(db, p, "Magazziniere carrellista", company="Altra Finta", description="muletto magazzino logistica turni")
    refresh(db, p)
    flags = {r["company"]: r["duplicate"] for r in similar(db, a.id)}
    assert flags == {"Ditta Finta": True, "Altra Finta": False}


def test_vectors_follow_text_changes(db: Session, encoder: None) -> None:
    p = _profile(db)
    job = _job(db, p, "Cuoco")
    assert refresh(db, p) >= 1
    assert refresh(db, p) == 0  # niente cambiato: niente da ricalcolare
    job.data = {**job.data, "title": "Pizzaiolo"}
    db.add(job)
    db.commit()
    assert refresh(db, p) == 1


def test_empty_profile_has_no_affinity(db: Session, encoder: None) -> None:
    p = _profile(db)
    job = _job(db, p, "Magazziniere")
    refresh(db, p)
    assert affinity_of(db, p, [job.id]) == {}  # profilo vuoto: nessun confronto, nessun errore


def test_prefilter_marks_low_affinity(db: Session, encoder: None) -> None:
    p = _profile(db, sheet={"basics": {"label": "Magazziniere"}, "skills": [{"name": "muletto"}]},
                 prefs={"roles_wanted": ["magazziniere", "logistica"]})
    good = _job(db, p, "Magazziniere muletto logistica")
    bad = _job(db, p, "Programmatore Python backend")
    keep, low = prefilter(db, p, [good, bad], threshold=20)
    assert keep == [good] and [j.id for j, _ in low] == [bad.id]


def test_no_text_leaves_the_pc(db: Session, encoder: None, monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_a: object, **_k: object) -> None:
        raise AssertionError("nessuna chiamata di rete per l'affinità")

    monkeypatch.setattr(httpx.Client, "send", blocked)
    p = _profile(db, sheet={"basics": {"label": "Cuoco"}})
    job = _job(db, p, "Cuoco di linea")
    refresh(db, p)
    similar(db, job.id)
    affinity_of(db, p, [job.id])


def test_api_status_and_similar(client: TestClient, db: Session, superuser_token_headers: dict[str, str],
                                encoder: None) -> None:
    status = client.get(f"{API}/affinity/status", headers=superuser_token_headers)
    assert status.status_code == 200 and status.json()["available"] is True
    p = _profile(db)
    job = _job(db, p, "Magazziniere")
    _job(db, p, "Magazziniere notturno")
    r = client.get(f"{API}/profiles/{p.id}/jobs/{job.id}/similar", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()[0]["title"] == "Magazziniere notturno"


def test_search_prefilter_only_when_enabled(db: Session, encoder: None) -> None:
    from searchjob.jobs.models import JobMatch
    from searchjob.jobs.search import _affinity_prefilter
    from searchjob.settings.service import get_settings

    p = _profile(db, sheet={"basics": {"label": "Magazziniere"}}, prefs={"roles_wanted": ["magazziniere"]})
    good = _job(db, p, "Magazziniere muletto")
    bad = _job(db, p, "Programmatore Python backend")
    assert _affinity_prefilter(db, p, [good, bad]) == [good, bad]  # spento di serie: nulla cambia
    s = get_settings(db)
    s.affinity_prefilter, s.affinity_threshold = True, 20
    db.add(s)
    db.commit()
    try:
        assert _affinity_prefilter(db, p, [good, bad]) == [good]
        match = db.get(JobMatch, bad.id)
        assert match is not None and match.excluded_reasons[0].startswith("Poco affine al profilo")
    finally:
        s.affinity_prefilter = False
        db.add(s)
        db.commit()


def test_model_loads_embeddings_without_copying(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Il modello si legge con la mappatura in memoria: la tabella dei vettori resta su disco (meno RAM)."""
    import json
    import struct

    import numpy as np
    from tokenizers import Tokenizer, models, pre_tokenizers

    vocab = {"[UNK]": 0, "[PAD]": 1, "magazziniere": 2, "cuoco": 3}
    tok = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.save(str(tmp_path / "tokenizer.json"))
    emb = np.eye(4, 8, dtype=np.float32)
    header = json.dumps({"embeddings": {"dtype": "F32", "shape": [4, 8], "data_offsets": [0, emb.nbytes]}}).encode()
    (tmp_path / "model.safetensors").write_bytes(struct.pack("<Q", len(header)) + header + emb.tobytes())
    (tmp_path / "config.json").write_text(json.dumps({"normalize": True}))
    loaded = model.load_static(tmp_path)
    assert isinstance(loaded.embedding, np.memmap)
    out = loaded.encode(["magazziniere", "cuoco"])
    assert out.shape == (2, 8) and float(out[0] @ out[1]) == 0.0


def test_same_text_but_different_role_is_not_a_duplicate(db: Session, encoder: None) -> None:
    """Misurato su annunci veri: «Staff Product Engineer» e «Product Engineer» hanno lo stesso testo ma sono posti diversi."""
    p = _profile(db)
    a = _job(db, p, "Staff Product Engineer", description="build product features with the team daily")
    _job(db, p, "Product Engineer", description="build product features with the team daily")
    refresh(db, p)
    assert [r["duplicate"] for r in similar(db, a.id)] == [False]
