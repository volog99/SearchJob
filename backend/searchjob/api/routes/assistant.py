import json
import logging
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, update
from sqlmodel import Session, col, delete, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.applications.models import Application
from searchjob.applications.quick_apply import quick_apply
from searchjob.assistant import interview_sim
from searchjob.assistant.chat import chat_turn
from searchjob.assistant.feedback import Feedback
from searchjob.assistant.models import ChatMessage, Conversation
from searchjob.connectors import service as connector_service
from searchjob.core.db import engine
from searchjob.core.errors import described
from searchjob.profiles.models import Profile, get_owned_profile

log = logging.getLogger(__name__)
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


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def _sse(event: dict[str, Any]) -> str:
    return f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


@router.post("/conversations/{conversation_id}/messages")
def send_message(conversation_id: uuid.UUID, body: ChatIn, session: SessionDep, user: CurrentUser) -> StreamingResponse:
    """Stream SSE dei passi («step»), della risposta («message») o dell'errore («error»)."""
    conv = owned_conversation(session, user, conversation_id)  # 404 prima che lo stream parta
    conv_id, profile_id = conv.id, conv.profile_id

    def stream() -> Iterator[str]:
        with Session(engine) as own:  # sessione propria: lo stream vive oltre la richiesta
            own_conv, profile = own.get(Conversation, conv_id), own.get(Profile, profile_id)
            assert own_conv is not None and profile is not None
            try:
                for event in chat_turn(own, profile, own_conv, body.text):
                    yield _sse(event)
            except Exception as exc:  # noqa: BLE001 - lo stream si chiude sempre con un evento leggibile
                own.rollback()
                log.exception("Errore dell'assistente")
                yield _sse({"type": "error", "label": described("Errore imprevisto dell'assistente", exc)[:250]})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


class FeedbackOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    profile_id: uuid.UUID | None
    text: str
    created_at: datetime


@router.post("/chat-messages/{message_id}/confirm")
def confirm_proposal(message_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, Any]:
    """Esegue la proposta di un messaggio dell'assistente, una sola volta."""
    msg = session.get(ChatMessage, message_id)
    if msg is None:
        raise HTTPException(404, "Messaggio non trovato")
    conv = owned_conversation(session, user, msg.conversation_id)
    data = dict(msg.data or {})
    proposal = data.get("proposta")
    if not proposal:
        raise HTTPException(409, "Nessuna azione da confermare")
    if data.get("confermata_il"):
        raise HTTPException(409, "Azione già confermata")
    data["confermata_il"] = datetime.now(UTC).isoformat()
    claimed = session.execute(  # atomico: un doppio clic conferma una sola volta
        update(ChatMessage).where(col(ChatMessage.id) == msg.id,
                                  func.json_extract(ChatMessage.data, "$.confermata_il").is_(None))
        .values(data=data))
    session.commit()
    if claimed.rowcount != 1:  # type: ignore[attr-defined]
        raise HTTPException(409, "Azione già confermata")
    session.refresh(msg)
    profile = get_owned_profile(session, user, conv.profile_id)
    try:
        return _run_proposal(session, user, profile, proposal)
    except Exception:  # azione non riuscita (cassaforte bloccata, servizio giù): si potrà riprovare
        msg.data = {k: v for k, v in data.items() if k != "confermata_il"}
        session.add(msg)
        session.commit()
        raise


def _run_proposal(session: SessionDep, user: Any, profile: Profile, proposal: dict) -> dict[str, Any]:
    kind = proposal.get("tipo")
    if kind == "candidati":
        try:
            job_id = uuid.UUID(str(proposal.get("job_id")))
            app = quick_apply(session, profile, job_id, user_email=user.email)
        except (ValueError, LookupError):
            raise HTTPException(404, "Annuncio non trovato") from None
        if app.status == "anteprima":  # il clic dell'Assistente prepara soltanto: l'invio è «Conferma» (C0c)
            return {"tipo": kind, "esito": app.status, "candidatura": str(app.id), "annuncio": str(job_id),
                    "motivo": "Anteprima pronta: rivedila e premi «Conferma»"}
        return {"tipo": kind, "esito": app.status, "motivo": app.reason}
    if kind == "segnalazione":
        session.add(Feedback(user_id=user.id, profile_id=profile.id, text=str(proposal.get("testo") or "")[:4000]))
        session.commit()
        return {"tipo": kind, "esito": "registrata"}
    if kind == "azione_connettore":
        try:
            conn = connector_service.owned(session, user, uuid.UUID(str(proposal.get("connector_id"))))
        except ValueError:
            raise HTTPException(404, "Connettore non trovato") from None
        args = proposal.get("args") if isinstance(proposal.get("args"), dict) else {}
        tool = str(proposal.get("tool") or "")
        if not any(t.get("name") == tool for t in conn.tools or []):
            raise HTTPException(409, "Strumento non disponibile su questo connettore")
        result = connector_service.call(conn, tool, args)
        return {"tipo": kind, "esito": "errore" if result.is_error else "eseguita", "dettaglio": result.text[:2000]}
    return {"tipo": kind, "esito": "ok"}  # «vai»: la navigazione è nel client


@router.get("/feedback", response_model=list[FeedbackOut])
def list_feedback(session: SessionDep, _admin: AdminUser) -> list[Feedback]:
    return list(session.exec(select(Feedback).order_by(col(Feedback.created_at).desc()).limit(200)).all())


@router.post("/applications/{application_id}/simulation", response_model=ConversationOut)
def start_simulation(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Conversation:
    app = session.get(Application, application_id)
    if app is None:
        raise HTTPException(404, "Candidatura non trovata")
    profile = get_owned_profile(session, user, app.profile_id)
    try:
        return interview_sim.start_simulation(session, profile, app)
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}") from None


@router.post("/conversations/{conversation_id}/answer", response_model=ChatMessageOut)
def answer_simulation(conversation_id: uuid.UUID, body: ChatIn, session: SessionDep,
                      user: CurrentUser) -> dict[str, Any]:
    conv = owned_conversation(session, user, conversation_id)
    profile = get_owned_profile(session, user, conv.profile_id)
    try:
        return interview_sim.answer(session, profile, conv, body.text)
    except interview_sim.SimulationOver:
        raise HTTPException(409, "La simulazione è conclusa: avviane una nuova") from None
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}") from None
