"""NuExtract consigliato e predefinito dell'Estrattore quando la «Verifica» di Ollama lo trova (tappa N1)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, delete, select

from searchjob.ai import keycheck, roles, runner
from searchjob.ai.models import AiCall, AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.core.config import settings
from searchjob.core.keys_models import KeyStatus
from searchjob.jobs import limits
from searchjob.jobs.sources import extract_ai
from searchjob.jobs.sources.base import SourceDeferred
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

URL = f"{settings.API_V1_STR}/ai"
NUEXTRACT = "nuextract3-searchjob:latest"


@pytest.fixture(autouse=True)
def clean(db: Session):  # type: ignore[no-untyped-def]
    def wipe() -> None:
        for table in (RoleSetting, ProviderConnection, KeyStatus, AiSettings):
            db.exec(delete(table))  # type: ignore[call-overload]
        db.commit()

    wipe()
    yield
    wipe()


def _conn(db: Session, provider: str, label: str, offers: list[str] | None = None,
          ok: bool = True) -> ProviderConnection:
    """`offers` None: collegamento mai verificato."""
    conn = ProviderConnection(kind="locale" if provider == "ollama" else "api", provider=provider, label=label)
    db.add(conn)
    db.commit()
    if offers is not None:
        db.add(KeyStatus(key_ref=str(conn.id), ok=True, checked_at=datetime.now(UTC),
                         offers=[{"id": i, "ok": ok} for i in offers]))
        db.commit()
    return conn


def _chain(db: Session, role: str = "estrattore") -> list[str]:
    db.expire_all()
    return [model for _, model in runner.role_chain(db, roles.load_role(role, runner.ROLES_DIR))]


def _recommended(client: TestClient, h: dict[str, str]) -> tuple[str, str]:
    """(scelta iniziale, riga del ruolo in Impostazioni → AI)."""
    first = {c["role"]: c for c in client.get(f"{URL}/first-choice", headers=h).json()}
    rows = {r["role"]: r for r in client.get(f"{URL}/roles", headers=h).json()}
    return first["estrattore"]["recommended"]["model"], rows["estrattore"]["recommendation"]["best"]["id"]


def test_installed_nuextract_is_recommended_and_first_in_auto(client: TestClient, db: Session,
                                                             superuser_token_headers: dict[str, str]) -> None:
    _conn(db, "anthropic", "Cloud")
    pc = _conn(db, "ollama", "PC", ["qwen3:14b", NUEXTRACT])
    assert _recommended(client, superuser_token_headers) == (NUEXTRACT, NUEXTRACT)
    spec = roles.load_role("estrattore", runner.ROLES_DIR)
    conn, model = runner.role_chain(db, spec)[0]
    assert (conn.id, model) == (pc.id, NUEXTRACT)
    assert _chain(db).count(NUEXTRACT) == 1


def test_recommended_link_is_the_one_that_has_it(client: TestClient, db: Session,
                                                 superuser_token_headers: dict[str, str]) -> None:
    _conn(db, "ollama", "Altro", ["qwen3:14b"])
    pc = _conn(db, "ollama", "PC", [NUEXTRACT])
    first = {c["role"]: c for c in client.get(f"{URL}/first-choice", headers=superuser_token_headers).json()}
    assert first["estrattore"]["recommended"]["connection_id"] == str(pc.id)
    assert runner.role_chain(db, roles.load_role("estrattore", runner.ROLES_DIR))[0][0].id == pc.id


@pytest.mark.parametrize(("offers", "ok"), [(None, True), ([], True), (["qwen3:14b"], True), ([NUEXTRACT], False)])
def test_without_installed_nuextract_nothing_changes(client: TestClient, db: Session,
                                                     superuser_token_headers: dict[str, str],
                                                     offers: list[str] | None, ok: bool) -> None:
    """Mai verificato, elenco vuoto, modello assente o «non più disponibile»."""
    _conn(db, "anthropic", "Cloud")
    _conn(db, "ollama", "PC", offers, ok)
    first, row = _recommended(client, superuser_token_headers)
    assert first == "qwen3:14b" and row != NUEXTRACT
    assert _chain(db)[0] == row


def test_saved_choice_stays_first(db: Session) -> None:
    cloud = _conn(db, "anthropic", "Cloud")
    _conn(db, "ollama", "PC", [NUEXTRACT])
    db.add(RoleSetting(role="estrattore", mode="fisso", connection_id=cloud.id, model="claude-sonnet-5-5",
                       chosen_at=datetime.now(UTC)))
    db.commit()
    assert _chain(db)[:2] == ["claude-sonnet-5-5", NUEXTRACT]  # la scelta resta; il consigliato è la prima riserva
    row = db.get(RoleSetting, "estrattore")
    assert row is not None and (row.mode, row.model) == ("fisso", "claude-sonnet-5-5")


def test_stop_reserve_keeps_only_the_saved_choice(db: Session) -> None:
    cloud = _conn(db, "anthropic", "Cloud")
    _conn(db, "ollama", "PC", [NUEXTRACT])
    db.add(RoleSetting(role="estrattore", mode="fisso", connection_id=cloud.id, model="claude-sonnet-5-5",
                       fallback="fermati"))
    db.commit()
    assert _chain(db) == ["claude-sonnet-5-5"]


def test_other_roles_never_get_nuextract(db: Session) -> None:
    _conn(db, "ollama", "PC", [NUEXTRACT])
    assert NUEXTRACT not in _chain(db, "valutatore")


def test_key_check_says_the_extractor_would_use_it() -> None:
    used = {r["role"]: r["model"] for r in keycheck.would_use(["qwen3:14b", NUEXTRACT], "bilanciato")}
    assert used[roles.load_role("estrattore", runner.ROLES_DIR).label] == NUEXTRACT
    without = {r["role"]: r["model"] for r in keycheck.would_use(["qwen3:14b"], "bilanciato")}
    assert without[roles.load_role("estrattore", runner.ROLES_DIR).label] == "qwen3:14b"


def test_key_check_of_another_service_never_says_nuextract() -> None:
    label = roles.load_role("estrattore", runner.ROLES_DIR).label
    for ids, expected in (([NUEXTRACT], None), (["qwen3:14b", NUEXTRACT], "qwen3:14b")):
        used = {r["role"]: r["model"] for r in keycheck.would_use(ids, "bilanciato", provider="lmstudio")}
        assert used[label] == expected


# --- tetto del modello locale a 0 («niente modello locale») -----------------------------------------------------

PAGE = "<html><body><h1>Magazziniere</h1><p>Cerchiamo un magazziniere a Torino.</p></body></html>"
REPLY = '{"postings": [{"title": "Magazziniere"}]}'


@pytest.fixture()
def zero_cap(db: Session, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(limits, "limits", lambda session: limits.Limits(local_pages_per_run=0))
    owner = db.exec(select(User).where(col(User.is_superuser).is_(True))).first()
    profile = Profile(owner_id=owner.id, name="Tetto zero")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    fakes = {"PC": FakeProvider([REPLY] * 3, is_local=True), "Cloud": FakeProvider([REPLY] * 3)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    yield profile, fakes
    db.exec(delete(AiCall))  # type: ignore[call-overload]
    db.delete(profile)
    db.commit()


def _read(db: Session, profile: Profile) -> list[str]:
    with limits.search_round(db):
        return [j.title for j in extract_ai.extract_postings(db, profile.id, PAGE, "https://esempio.test/lavoro")]


@pytest.mark.parametrize("fallback", ["consigliato", "fermati"])
def test_zero_cap_skips_the_default_local_model(db: Session, zero_cap, fallback: str) -> None:  # type: ignore[no-untyped-def]
    profile, fakes = zero_cap
    _conn(db, "ollama", "PC", [NUEXTRACT])
    _conn(db, "anthropic", "Cloud")
    db.add(RoleSetting(role="estrattore", mode="auto", fallback=fallback))
    db.commit()
    assert _read(db, profile) == ["Magazziniere"]
    assert fakes["PC"].calls == [] and len(fakes["Cloud"].calls) == 1


def test_zero_cap_never_falls_back_to_a_local_model(db: Session, zero_cap) -> None:  # type: ignore[no-untyped-def]
    profile, fakes = zero_cap
    _conn(db, "ollama", "PC", [NUEXTRACT])
    _conn(db, "anthropic", "Cloud")
    fakes["Cloud"].__init__([ProviderError("unavailable", "fermo")] * 9)
    with pytest.raises(runner.AllModelsFailed):
        _read(db, profile)
    assert fakes["PC"].calls == []


def test_zero_cap_without_cloud_still_defers(db: Session, zero_cap) -> None:  # type: ignore[no-untyped-def]
    profile, fakes = zero_cap
    _conn(db, "ollama", "PC", [NUEXTRACT])
    with pytest.raises(SourceDeferred):
        _read(db, profile)
    assert fakes["PC"].calls == []


def test_zero_cap_keeps_a_fixed_local_choice(db: Session, zero_cap) -> None:  # type: ignore[no-untyped-def]
    profile, fakes = zero_cap
    pc = _conn(db, "ollama", "PC", [NUEXTRACT])
    _conn(db, "anthropic", "Cloud")
    db.add(RoleSetting(role="estrattore", mode="fisso", connection_id=pc.id, model=NUEXTRACT,
                       chosen_at=datetime.now(UTC)))
    db.commit()
    with pytest.raises(SourceDeferred):
        _read(db, profile)
    assert fakes["Cloud"].calls == []
