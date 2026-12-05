import contextlib
from typing import Annotated, Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from searchjob import monitor
from searchjob.api.deps import SessionDep
from searchjob.core.security import get_password_hash
from searchjob.models import (
    User,
    UserPublic,
)

router = APIRouter(tags=["private"], prefix="/private")


class PrivateUserCreate(BaseModel):
    email: str
    password: str
    full_name: str
    is_verified: bool = False


@router.post("/users/", response_model=UserPublic)
def create_user(user_in: PrivateUserCreate, session: SessionDep) -> Any:
    """
    Create a new user.
    """

    user = User(
        email=user_in.email,
        full_name=user_in.full_name,
        hashed_password=get_password_hash(user_in.password),
    )

    session.add(user)
    session.commit()

    return user


class MonitorDemo(BaseModel):
    scenario: Literal["base", "errore", "azzera"]
    label: Annotated[str, Field(max_length=60)] = "Indeed"  # nome della fonte finta: unico per ogni prova


@router.post("/monitor/demo", status_code=204)
def monitor_demo(body: MonitorDemo) -> None:
    """Eventi finti pubblicati dal bus vero, per le prove della finestra del monitor."""
    if body.scenario == "azzera":
        monitor.restart()
    elif body.scenario == "errore":
        with contextlib.suppress(ConnectionError), monitor.step(monitor.SourceEvent(kind="rss", name=body.label)):
            raise ConnectionError
    else:
        with monitor.activity(monitor.ActivityEvent(kind="lavoro", name="document.analyze")):
            monitor.publish(monitor.DocumentEvent(document_type="Carta d'identità"))
            with monitor.step(monitor.SourceEvent(kind="rss", name=body.label)) as source:
                source.update(jobs=34)
            with monitor.step(monitor.AiEvent(role="analista_documenti", provider="ollama", model="qwen3",
                                              local=True)) as call:
                call.update(input_tokens=1820, output_tokens=410)
