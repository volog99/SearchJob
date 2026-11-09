from collections.abc import Generator

import pytest
from sqlmodel import Session, delete

from searchjob.agent_errors.models import AgentError, RoleRule


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Generator[None]:
    """Errori e regole sono globali: ogni test parte da zero e non lascia regole attive agli altri."""
    for table in (RoleRule, AgentError):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    yield
    for table in (RoleRule, AgentError):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
