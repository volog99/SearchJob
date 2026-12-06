"""Centro «Avvisi» (F49): un elenco calcolato «Da fare tu» più le notizie; ogni sorgente può essere vuota o guasta."""

import uuid

import pytest
from sqlmodel import Session, delete, select

from searchjob.agent_errors.models import AgentError
from searchjob.connectors.models import Connector
from searchjob.core.config import settings
from searchjob.dashboard import avvisi as avvisi_mod
from searchjob.dashboard.avvisi import avvisi
from searchjob.jobs.models import Source
from searchjob.models import Proposal, User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


@pytest.fixture
def profile(db: Session) -> Profile:
    db.exec(delete(AgentError))  # type: ignore[call-overload]
    db.exec(delete(Connector))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Avvisi {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_empty_profile_has_nothing_to_do(db: Session, profile: Profile) -> None:
    out = avvisi(db, profile, admin=False)
    assert out.da_fare == [] and out.notizie == [] and out.non_lette == 0


def test_each_source_adds_its_item(db: Session, profile: Profile) -> None:
    db.add(Source(profile_id=profile.id, kind="adzuna", name="Adzuna finta", status="errore"))
    db.add(Connector(owner_id=profile.owner_id, name="Calendario finto", transport="http", status="errore",
                     last_error="non risponde"))
    db.add(Proposal(profile_id=profile.id, patch={"work": []}, status="in_attesa"))
    db.add(AgentError(role="valutatore", kind="json_invalido", severity="grave"))
    db.commit()
    out = avvisi(db, profile, admin=True)
    kinds = {a.kind for a in out.da_fare}
    assert {"fonte", "connettore", "fatti", "errori_agenti"} <= kinds
    assert all(a.link.startswith("/") and a.title for a in out.da_fare)


def test_resolved_or_minor_things_do_not_appear(db: Session, profile: Profile) -> None:
    db.add(Proposal(profile_id=profile.id, patch={}, status="accettata"))
    db.add(AgentError(role="valutatore", kind="altro", severity="banale"))
    db.add(Connector(owner_id=profile.owner_id, name="Ok", transport="http", status="ok"))
    db.commit()
    assert avvisi(db, profile, admin=False).da_fare == []


def test_unread_news_counted_and_read_ones_kept(db: Session, profile: Profile) -> None:
    db.add(Notification(profile_id=profile.id, kind="risposta", title="Risposta da Ditta Finta", read=False))
    db.add(Notification(profile_id=profile.id, kind="risposta", title="Vecchia", read=True))
    db.commit()
    out = avvisi(db, profile, admin=False)
    assert out.non_lette == 1 and len(out.notizie) == 2 and out.notizie[0].read is False


def test_agent_errors_only_for_the_admin(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(avvisi_mod.agent_errors, "open_serious", lambda session: 2)
    assert "errori_agenti" not in [a.kind for a in avvisi(db, profile, admin=False).da_fare]
    assert "errori_agenti" in [a.kind for a in avvisi(db, profile, admin=True).da_fare]


def test_one_broken_source_does_not_hide_the_others(db: Session, profile: Profile,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    db.add(Proposal(profile_id=profile.id, patch={"work": []}, status="in_attesa"))
    db.commit()

    def boom(*a: object, **k: object) -> list:
        raise RuntimeError("guasto finto")

    monkeypatch.setattr(avvisi_mod, "_dalla_dashboard", boom)
    out = avvisi(db, profile, admin=False)
    assert [a.kind for a in out.da_fare] == ["fatti"]


def test_route_is_owned_and_returns_the_shape(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                              normal_user_token_headers: dict[str, str], profile: Profile) -> None:
    r = client.get(f"{API}/profiles/{profile.id}/avvisi", headers=superuser_token_headers)
    assert r.status_code == 200 and set(r.json()) == {"da_fare", "notizie", "non_lette"}
    assert client.get(f"{API}/profiles/{profile.id}/avvisi", headers=normal_user_token_headers).status_code == 404
