"""«Le mie azioni» (F17): registro per profilo con Annulla; profilo vuoto, azione già annullata, altri utenti."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.useractions import service
from searchjob.useractions.models import UserAction

API = settings.API_V1_STR


def _profile(db: Session, email: str = settings.FIRST_SUPERUSER) -> Profile:
    owner = db.exec(select(User).where(User.email == email)).one()
    p = Profile(owner_id=owner.id, name=f"Azioni {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _match(db: Session, p: Profile, status: str = "nuovo", saved_at: datetime | None = None) -> JobMatch:
    job = Job(profile_id=p.id, data={"title": "Magazziniere finto"})
    db.add(job)
    db.commit()
    m = JobMatch(job_id=job.id, profile_id=p.id, score=80, status=status, saved_at=saved_at)
    db.add(m)
    db.commit()
    return m


def test_empty_profile_has_no_actions(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    r = client.get(f"{API}/profiles/{p.id}/user-actions", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json() == []


def test_register_list_and_undo_restores_previous_state(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                                        db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    m = _match(db, p, status="salvato", saved_at=datetime.now(UTC))
    body = {"kind": "annuncio_salvato", "label": "Annuncio salvato",
            "payload": {"job_id": str(m.job_id), "previous_status": "nuovo"}}
    made = client.post(f"{API}/profiles/{p.id}/user-actions", headers=h, json=body)
    assert made.status_code == 200 and made.json()["undone"] is False
    listed = client.get(f"{API}/profiles/{p.id}/user-actions", headers=h).json()
    assert [a["label"] for a in listed] == ["Annuncio salvato"]
    undone = client.post(f"{API}/user-actions/{made.json()['id']}/undo", headers=h)
    assert undone.status_code == 200 and undone.json()["undone"] is True
    db.expire_all()
    back = db.get(JobMatch, m.job_id)
    assert back is not None and back.status == "nuovo" and back.saved_at is None


def test_second_undo_says_already_done_without_touching_data(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                                             db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    m = _match(db, p, status="salvato", saved_at=datetime.now(UTC))
    a = client.post(f"{API}/profiles/{p.id}/user-actions", headers=h, json={
        "kind": "annuncio_salvato", "label": "x", "payload": {"job_id": str(m.job_id), "previous_status": "nuovo"}}).json()
    assert client.post(f"{API}/user-actions/{a['id']}/undo", headers=h).status_code == 200
    again = client.post(f"{API}/user-actions/{a['id']}/undo", headers=h)
    assert again.status_code == 409 and "già annullata" in again.json()["detail"]


def test_undo_when_state_changed_stays_on_that_action(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                                     db: Session) -> None:
    """L'annuncio è stato cancellato: l'Annulla dice perché non si può, l'azione resta annullabile in elenco."""
    p, h = _profile(db), superuser_token_headers
    m = _match(db, p, status="salvato", saved_at=datetime.now(UTC))
    a = client.post(f"{API}/profiles/{p.id}/user-actions", headers=h, json={
        "kind": "annuncio_salvato", "label": "x", "payload": {"job_id": str(m.job_id), "previous_status": "nuovo"}}).json()
    db.delete(db.get(Job, m.job_id))
    db.commit()
    r = client.post(f"{API}/user-actions/{a['id']}/undo", headers=h)
    assert r.status_code == 409 and "non c'è più" in r.json()["detail"]
    row = db.get(UserAction, uuid.UUID(a["id"]))
    db.refresh(row)
    assert row is not None and row.undone_at is None


def test_undo_by_job_picks_that_job_even_with_same_title_and_old_row(
        client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    """Due annunci con lo stesso titolo: l'Annulla per job_id tocca solo quello; vale anche per una riga di ieri."""
    p, h = _profile(db), superuser_token_headers
    a, b = (_match(db, p, status="salvato", saved_at=datetime.now(UTC)) for _ in range(2))
    rows = [service.record(db, p.id, "annuncio_salvato", "Annuncio salvato: Magazziniere finto",
                           {"job_id": str(m.job_id), "previous_status": "nuovo"}) for m in (a, b)]
    rows[0].created_at = datetime.now(UTC) - timedelta(days=1)  # dopo mezzanotte non è nel registro di oggi
    db.add(rows[0])
    db.commit()
    r = client.post(f"{API}/profiles/{p.id}/user-actions/saved-jobs/{a.job_id}/undo", headers=h)
    assert r.status_code == 200 and r.json()["id"] == str(rows[0].id)
    db.expire_all()
    assert db.get(JobMatch, a.job_id).status == "nuovo" and db.get(JobMatch, b.job_id).status == "salvato"
    again = client.post(f"{API}/profiles/{p.id}/user-actions/saved-jobs/{a.job_id}/undo", headers=h)
    assert again.status_code == 409 and "niente da annullare" in again.json()["detail"]


def test_undo_by_job_of_another_users_profile_is_404(
        client, normal_user_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    r = client.post(f"{API}/profiles/{p.id}/user-actions/saved-jobs/{uuid.uuid4()}/undo",
                    headers=normal_user_token_headers)
    assert r.status_code == 404


def test_unknown_kind_and_bad_payload_are_refused(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p, h = _profile(db), superuser_token_headers
    url = f"{API}/profiles/{p.id}/user-actions"
    assert client.post(url, headers=h, json={"kind": "inventata", "label": "x", "payload": {}}).status_code == 422
    bad = client.post(url, headers=h, json={"kind": "annuncio_salvato", "label": "x", "payload": {"job_id": "no"}})
    assert bad.status_code == 422
    assert client.get(url, headers=h).json() == []


def test_other_users_profile_is_404(client, normal_user_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    assert client.get(f"{API}/profiles/{p.id}/user-actions", headers=normal_user_token_headers).status_code == 404
    mine = service.record(db, p.id, "annuncio_salvato", "x", {"job_id": str(uuid.uuid4()), "previous_status": "nuovo"})
    assert client.post(f"{API}/user-actions/{mine.id}/undo", headers=normal_user_token_headers).status_code == 404


def test_only_todays_actions_listed_newest_first(db: Session) -> None:
    p = _profile(db)
    old = service.record(db, p.id, "annuncio_salvato", "vecchia", {"job_id": str(uuid.uuid4()), "previous_status": "nuovo"})
    old.created_at = datetime.now(UTC) - timedelta(days=2)
    db.add(old)
    db.commit()
    service.record(db, p.id, "annuncio_salvato", "prima", {"job_id": str(uuid.uuid4()), "previous_status": "nuovo"})
    new = service.record(db, p.id, "annuncio_salvato", "seconda", {"job_id": str(uuid.uuid4()), "previous_status": "nuovo"})
    new.created_at = datetime.now(UTC) + timedelta(seconds=5)
    db.add(new)
    db.commit()
    assert [a.label for a in service.today(db, p.id)] == ["seconda", "prima"]


def test_actions_go_with_the_profile(db: Session) -> None:
    p = _profile(db)
    action_id = service.record(db, p.id, "annuncio_salvato", "x",
                               {"job_id": str(uuid.uuid4()), "previous_status": "nuovo"}).id
    db.delete(p)
    db.commit()
    db.expire_all()
    assert db.get(UserAction, action_id) is None


def test_record_unknown_kind_raises(db: Session) -> None:
    p = _profile(db)
    with pytest.raises(service.UnknownKind):
        service.record(db, p.id, "inventata", "x", {})


def test_saving_a_job_from_the_api_appears_in_my_actions_and_can_be_undone(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                                                           db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    m = _match(db, p)
    saved = client.post(f"{API}/jobs/{m.job_id}/status", headers=h, json={"status": "salvato"})
    assert saved.status_code == 200
    listed = client.get(f"{API}/profiles/{p.id}/user-actions", headers=h).json()
    assert [a["kind"] for a in listed] == ["annuncio_salvato"]
    # salvare di nuovo lo stesso annuncio non aggiunge una seconda riga
    client.post(f"{API}/jobs/{m.job_id}/status", headers=h, json={"status": "salvato"})
    assert len(client.get(f"{API}/profiles/{p.id}/user-actions", headers=h).json()) == 1
    assert client.post(f"{API}/user-actions/{listed[0]['id']}/undo", headers=h).status_code == 200
    db.expire_all()
    back = db.get(JobMatch, m.job_id)
    assert back is not None and back.status == "nuovo" and back.saved_at is None
