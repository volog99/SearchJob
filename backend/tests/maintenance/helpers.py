"""Database SQLite di prova su file, separato da quello condiviso dei test: VACUUM, backup e pulizia ci lavorano
senza toccare i dati degli altri test."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from searchjob.core.dbcheck import code_head
from searchjob.maintenance import Locations
from searchjob.models import User
from searchjob.profiles.models import Profile


def make_engine(db_path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection: Any, _record: Any) -> None:
        dbapi_connection.execute("PRAGMA foreign_keys=ON")
        dbapi_connection.execute("PRAGMA journal_mode=WAL")

    SQLModel.metadata.create_all(engine)
    with engine.begin() as con:  # come un database migrato: il backup controlla anche questa tabella
        con.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)"))
        con.execute(text("DELETE FROM alembic_version"))
        con.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": code_head()})
    return engine


@contextmanager
def data_with_db(tmp_path: Path) -> Iterator[tuple[Locations, Engine]]:
    """Cartella dei dati finta con searchjob.db (schema completo, nessuna riga)."""
    data = tmp_path / "data"
    data.mkdir()
    engine = make_engine(data / "searchjob.db")
    try:
        yield Locations(data_dir=data, db_path=data / "searchjob.db"), engine
    finally:
        engine.dispose()


def make_profile(session: Session) -> Profile:
    user = User(email=f"prova-{uuid.uuid4().hex[:12]}@example.com", hashed_password="finta")
    session.add(user)
    session.commit()
    profile = Profile(owner_id=user.id, name="Profilo finto")
    session.add(profile)
    session.commit()
    return profile
