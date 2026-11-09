"""Un turno di chat: il ruolo «assistente» chiama strumenti di sola lettura (al massimo MAX_STEPS) e poi
risponde. Tutto passa da run_role, quindi pseudonimizzazione, catena di modelli e budget valgono sempre."""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, col, select

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.assistant.models import ChatMessage, Conversation
from searchjob.assistant.tools import describe_proposal, run_tool, tools_for
from searchjob.profiles.models import Profile

MAX_STEPS = 4
HISTORY = 20
FALLBACK = "Non sono riuscito a completare la richiesta: prova a riformularla."


def message_out(m: ChatMessage) -> dict[str, Any]:
    return {"id": str(m.id), "role": m.role, "content": m.content, "data": m.data,
            "created_at": m.created_at.isoformat()}


def _history(session: Session, conv: Conversation) -> list[dict[str, str]]:
    rows = session.exec(select(ChatMessage).where(ChatMessage.conversation_id == conv.id,
                                                  col(ChatMessage.role).in_(["user", "assistant"]))
                        .order_by(col(ChatMessage.created_at).desc()).limit(HISTORY)).all()
    return [{"ruolo": m.role, "testo": m.content} for m in reversed(rows)]


def _save(session: Session, conv: Conversation, role: str, content: str, data: dict | None = None) -> ChatMessage:
    msg = ChatMessage(conversation_id=conv.id, role=role, content=content, data=data)
    conv.updated_at = datetime.now(UTC)
    if conv.title is None and role == "user":
        conv.title = content[:80]
    session.add_all([msg, conv])
    session.commit()
    session.refresh(msg)
    return msg


def chat_turn(session: Session, profile: Profile, conv: Conversation, text: str) -> Iterator[dict[str, Any]]:
    _save(session, conv, "user", text)
    tools = tools_for(session, profile)
    catalog = [{"nome": t.name, "descrizione": t.description, "argomenti": t.args} for t in tools.values()]
    history, results, used = _history(session, conv), [], []
    for step in range(MAX_STEPS + 1):
        try:
            out = run_role("assistente", {"conversazione": history, "strumenti": catalog, "risultati": results},
                           profile_id=profile.id, session=session)
        except AllModelsFailed as exc:
            yield {"type": "error", "label": str(exc) or "AI non disponibile"}
            return
        if "strumento" in out:
            if step == MAX_STEPS:
                break  # troppi passi: risposta di ripiego
            name, args = str(out["strumento"]), out.get("argomenti") or {}
            tool = tools.get(name)
            yield {"type": "step", "label": tool.label if tool else f"Strumento sconosciuto: {name}"}
            result = run_tool(tool, session, profile, args) if tool else {"errore": f"strumento inesistente: {name}"}
            results.append({"strumento": name, "argomenti": args, "risultato": result})
            used.append(name)
            continue
        msg = _save(session, conv, "assistant", str(out.get("risposta") or FALLBACK),
                    {"proposta": describe_proposal(session, profile, out.get("proposta")), "strumenti": used})
        yield {"type": "message", "message": message_out(msg)}
        return
    msg = _save(session, conv, "assistant", FALLBACK, {"proposta": None, "strumenti": used})
    yield {"type": "message", "message": message_out(msg)}
