from sqlalchemy import text
from sqlmodel import Session

from searchjob.core.db import engine


def test_sqlite_wal_enabled() -> None:
    with Session(engine) as session:
        mode = session.exec(text("PRAGMA journal_mode")).scalar()  # type: ignore[call-overload]
    assert mode == "wal"
