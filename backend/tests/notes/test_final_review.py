"""Correzioni della revisione finale (Fase 6): ripristino senza perdite, stato dei collegamenti con Markdown."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.models import User
from searchjob.notes.service import get_note, link_status, restore, save, versions
from searchjob.profiles.models import Profile

DAY1 = datetime(2026, 11, 5, 10, tzinfo=UTC)


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Ripristino {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_restore_can_be_undone(db: Session) -> None:
    p = _profile(db)
    n = save(db, p.id, "VECCHIO", 0, DAY1)
    n = save(db, p.id, "TESTO DI OGGI", n.version, DAY1 + timedelta(days=4))
    now = DAY1 + timedelta(days=4, hours=1)
    [old] = versions(db, n, now)
    n = restore(db, n, old.id, now)  # ripristino per errore
    assert n.content == "VECCHIO"
    [backup] = [v for v in versions(db, n, now) if v.content == "TESTO DI OGGI"]
    n = restore(db, n, backup.id, now + timedelta(minutes=1))  # si annulla
    assert n.content == "TESTO DI OGGI"
    assert {v.content for v in versions(db, n, now)} >= {"VECCHIO", "TESTO DI OGGI"}


def test_work_after_restore_gets_its_daily_version(db: Session) -> None:
    p = _profile(db)
    n = save(db, p.id, "VECCHIO", 0, DAY1)
    n = save(db, p.id, "OGGI", n.version, DAY1 + timedelta(days=1))
    [old] = versions(db, n, DAY1 + timedelta(days=1))
    n = restore(db, n, old.id, DAY1 + timedelta(days=1, hours=1))
    n = save(db, p.id, "LAVORO DOPO IL RIPRISTINO", n.version, DAY1 + timedelta(days=1, hours=2))
    n = save(db, p.id, "domani", n.version, DAY1 + timedelta(days=2))
    assert "LAVORO DOPO IL RIPRISTINO" in {v.content for v in versions(db, n, DAY1 + timedelta(days=2))}


def test_markdown_does_not_make_fresh_links_modified() -> None:
    content = "Chiamare **Mario** domani\n\n- [ ] uno\n- [x] due\n\nPrimo paragrafo\n\nSecondo paragrafo"
    for snippet in ("Chiamare Mario domani", "uno\ndue", "Primo paragrafo\nSecondo paragrafo"):
        assert link_status(content, snippet, content.find(snippet.split()[0])) == "ok", snippet


_ = get_note
