import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, model_validator
from sqlmodel import Session, col, delete, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications.models import Application
from searchjob.assistant.models import ChatMessage, Conversation
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["assistant"])


class ConversationIn(BaseModel):
    kind: Literal["chat", "simulazione"] = "chat"
    application_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _simulation_needs_application(self) -> ConversationIn:
        if self.kind == "simulazione" and self.application_id is None:
            raise ValueError("La simulazione richiede una candidatura")
        return self


class ConversationOut(BaseModel):
    id: uuid.UUID
    kind: str
    application_id: uuid.UUID | None
    title: str | None
    created_at: datetime
    updated_at: datetime


class ChatMessageOut(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    data: dict[str, Any] | None
    created_at: datetime


def owned_conversation(session: Session, user: Any, conversation_id: uuid.UUID) -> Conversation:
    conv = session.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversazione non trovata")
    get_owned_profile(session, user, conv.profile_id)  # 404 se non è dell'utente
    return conv


@router.get("/profiles/{profile_id}/conversations", response_model=list[ConversationOut])
def list_conversations(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Conversation]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(Conversation).where(Conversation.profile_id == profile.id)
                             .order_by(col(Conversation.updated_at).desc()).limit(50)).all())


@router.post("/profiles/{profile_id}/conversations", response_model=ConversationOut)
def create_conversation(profile_id: uuid.UUID, body: ConversationIn, session: SessionDep,
                        user: CurrentUser) -> Conversation:
    profile = get_owned_profile(session, user, profile_id)
    if body.application_id is not None:
        app = session.get(Application, body.application_id)
        if app is None or app.profile_id != profile.id:
            raise HTTPException(404, "Candidatura non trovata")
    conv = Conversation(profile_id=profile.id, kind=body.kind, application_id=body.application_id)
    session.add(conv)
    session.commit()
    session.refresh(conv)
    return conv


@router.get("/conversations/{conversation_id}/messages", response_model=list[ChatMessageOut])
def list_messages(conversation_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[ChatMessage]:
    conv = owned_conversation(session, user, conversation_id)
    return list(session.exec(select(ChatMessage).where(ChatMessage.conversation_id == conv.id)
                             .order_by(col(ChatMessage.created_at))).all())


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    conv = owned_conversation(session, user, conversation_id)
    session.exec(delete(ChatMessage).where(ChatMessage.conversation_id == conv.id))  # type: ignore[call-overload]
    session.delete(conv)
    session.commit()
    return Response(status_code=204)
