"""Simulazione di colloquio: una domanda alla volta, valutazione di ogni risposta e giudizio finale.
La risposta modello usa solo fatti della scheda (verifica di fedeltà); altrimenti viene tolta."""

from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, col, select

from searchjob.ai.runner import run_role
from searchjob.applications.models import Application, InterviewPrep
from searchjob.assistant.models import ChatMessage, Conversation
from searchjob.cv.fidelity import check_fidelity
from searchjob.jobs.models import Job
from searchjob.privacy.sanitize import sanitize_external
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet
from searchjob.profiles.stories import Story

MAX_QUESTIONS = 8


class SimulationOver(Exception):
    pass


def _messages(session: Session, conv: Conversation) -> list[ChatMessage]:
    return list(session.exec(select(ChatMessage).where(ChatMessage.conversation_id == conv.id)
                             .order_by(col(ChatMessage.created_at))).all())


def _payload(session: Session, profile: Profile, app: Application, conv: Conversation | None) -> dict[str, Any]:
    job = session.get(Job, app.job_id)
    posting = dict(job.data or {}) if job else {}
    if posting.get("description"):
        posting["description"] = sanitize_external(posting["description"])[0][:4000]
    prep = session.get(InterviewPrep, app.id)
    history, question = [], None
    for m in _messages(session, conv) if conv else []:
        if m.role == "assistant" and (m.data or {}).get("domanda"):
            question = m.data["domanda"]  # type: ignore[index]
        elif m.role == "user" and question:
            history.append({"domanda": question, "risposta": m.content})
            question = None
    sheet = Sheet.model_validate(profile.sheet or {})
    return {"annuncio": posting, "scheda": sheet.model_dump(mode="json", exclude_none=True),
            "preparazione": [d.get("domanda") for d in (prep.data.get("domande") or [])] if prep else [],
            "storico": history, "domande_fatte": len(history), "massimo": MAX_QUESTIONS,
            "storie": [{"titolo": st.titolo, "competenze": st.competenze, "risultato": st.risultato}
                       for st in session.exec(select(Story).where(Story.profile_id == profile.id,
                                                                  Story.confermata == True))]}  # noqa: E712


def _faithful(sheet: Sheet, evaluation: dict | None) -> dict | None:
    if not evaluation:
        return None
    model = evaluation.get("risposta_modello")
    has_facts = bool(sheet.work or sheet.education or sheet.skills or sheet.patenti)
    if model and (not has_facts or check_fidelity(sheet, model)):
        evaluation = {**evaluation, "risposta_modello": None}  # inventata o senza fatti: tolta, mai corretta
    return evaluation


def _assistant(session: Session, conv: Conversation, data: dict[str, Any]) -> ChatMessage:
    text = data.get("giudizio_finale") if data.get("fine") else data.get("domanda")
    msg = ChatMessage(conversation_id=conv.id, role="assistant", content=str(text or ""), data=data)
    conv.updated_at = datetime.now(UTC)
    session.add_all([msg, conv])
    session.commit()
    session.refresh(msg)
    return msg


def start_simulation(session: Session, profile: Profile, app: Application) -> Conversation:
    job = session.get(Job, app.job_id)
    title = ((job.data or {}).get("title") if job else None) or "posizione"
    out = run_role("intervistatore", _payload(session, profile, app, None), profile_id=profile.id, session=session)
    conv = Conversation(profile_id=profile.id, kind="simulazione", application_id=app.id,
                        title=f"Simulazione: {title}"[:200])
    session.add(conv)
    session.commit()
    _assistant(session, conv, {"domanda": out.get("domanda") or "Mi parli di lei e del perché di questa candidatura.",
                               "valutazione": None, "fine": False, "numero": 1})
    session.refresh(conv)
    return conv


def answer(session: Session, profile: Profile, conv: Conversation, text: str) -> dict[str, Any]:
    """Valuta la risposta e pone la domanda successiva; dopo MAX_QUESTIONS chiude con il giudizio finale."""
    app = session.get(Application, conv.application_id) if conv.application_id else None
    messages = _messages(session, conv)
    if app is None or conv.kind != "simulazione" or any((m.data or {}).get("fine") for m in messages):
        raise SimulationOver("Simulazione conclusa")
    payload = _payload(session, profile, app, conv)
    payload["ultima_risposta"] = text
    payload["domande_fatte"] += 1
    out = run_role("intervistatore", payload, profile_id=profile.id, session=session)  # se fallisce non si salva nulla
    session.add(ChatMessage(conversation_id=conv.id, role="user", content=text))
    session.commit()
    done = bool(out.get("fine")) or payload["domande_fatte"] >= MAX_QUESTIONS
    data = {"valutazione": _faithful(Sheet.model_validate(profile.sheet or {}), out.get("valutazione")),
            "fine": done, "numero": payload["domande_fatte"] + 1,
            "domanda": None if done else out.get("domanda"),
            "giudizio_finale": (out.get("giudizio_finale") or "Simulazione conclusa.") if done else None}
    msg = _assistant(session, conv, data)
    return {"id": str(msg.id), "role": msg.role, "content": msg.content, "data": msg.data,
            "created_at": msg.created_at}
