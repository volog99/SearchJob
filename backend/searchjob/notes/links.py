"""Collegamenti degli appunti (spec Appunti §5). Lo snippet è una copia: se il testo nel foglio cambia il
collegamento risulta «modificato», se sparisce «rimosso». Cancellare la destinazione toglie il collegamento,
mai il testo del foglio."""

import re
import uuid
from datetime import datetime
from difflib import SequenceMatcher
from typing import Literal

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.jobs.models import is_listing
from searchjob.notes.models import Note, NoteLink

Kind = Literal["job", "application", "contact"]
MAX_TARGETS = 20


class LinkView(BaseModel):
    id: uuid.UUID
    target_kind: str
    target_id: uuid.UUID
    snippet: str
    status: Literal["ok", "modificato", "rimosso"]
    created_at: datetime


def _model(kind: str):  # noqa: ANN202
    from searchjob.applications.models import Application
    from searchjob.contacts.models import Contact
    from searchjob.jobs.models import Job

    return {"job": Job, "application": Application, "contact": Contact}[kind]


def _target(session: Session, profile_id: uuid.UUID, kind: str, target_id: uuid.UUID):  # noqa: ANN202
    row = session.get(_model(kind), target_id) if kind in ("job", "application", "contact") else None
    return row if row is not None and row.profile_id == profile_id else None


def plain(markdown: str) -> str:
    """Testo come lo vede l'editor: senza `**`, segni delle liste di controllo ed escape; paragrafi su una riga."""
    text = re.sub(r"(?m)^\s*[-*]\s+\[[ xX]\]\s?", "", markdown or "")
    text = text.replace("**", "")
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!>])", r"\1", text)
    return re.sub(r"\n{2,}", "\n", text)


def status(content: str, snippet: str, anchor: int) -> str:
    content = plain(content)
    if snippet and snippet in content:
        return "ok"
    window = content[max(0, anchor - 40): anchor + len(snippet) + 40]
    same = sum(b.size for b in SequenceMatcher(None, snippet, window, autojunk=False).get_matching_blocks())
    return "modificato" if snippet and same / len(snippet) >= 0.5 else "rimosso"


def link(session: Session, note: Note, kind: str, target_id: uuid.UUID, snippet: str, anchor: int) -> NoteLink:
    if _target(session, note.profile_id, kind, target_id) is None:
        raise LookupError("Destinazione non trovata")
    row = NoteLink(note_id=note.id, target_kind=kind, target_id=target_id, snippet=snippet.strip()[:2000],
                   anchor=max(0, anchor))
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def links_for(session: Session, profile_id: uuid.UUID, kind: str, target_id: uuid.UUID) -> list[LinkView]:
    if _target(session, profile_id, kind, target_id) is None:
        return []
    note = session.exec(select(Note).where(Note.profile_id == profile_id)).first()
    if note is None:
        return []
    rows = session.exec(select(NoteLink).where(NoteLink.note_id == note.id, NoteLink.target_kind == kind,
                                               NoteLink.target_id == target_id)
                        .order_by(col(NoteLink.created_at))).all()
    return [view(note, r) for r in rows]


def view(note: Note, row: NoteLink) -> LinkView:
    return LinkView(id=row.id, target_kind=row.target_kind, target_id=row.target_id, snippet=row.snippet,
                    status=status(note.content, row.snippet, row.anchor), created_at=row.created_at)  # type: ignore[arg-type]


def all_links(session: Session, profile_id: uuid.UUID) -> list[LinkView]:
    """Tutti i collegamenti del foglio (per evidenziare i pezzi collegati), senza gli orfani."""
    note = session.exec(select(Note).where(Note.profile_id == profile_id)).first()
    if note is None:
        return []
    rows = session.exec(select(NoteLink).where(NoteLink.note_id == note.id).order_by(col(NoteLink.created_at))).all()
    return [view(note, r) for r in rows if _target(session, profile_id, r.target_kind, r.target_id) is not None]


def drop_orphans(session: Session) -> int:
    dropped = 0
    for row in session.exec(select(NoteLink)).all():
        note = session.get(Note, row.note_id)
        if note is None or _target(session, note.profile_id, row.target_kind, row.target_id) is None:
            session.delete(row)
            dropped += 1
    session.commit()
    return dropped


def targets(session: Session, profile_id: uuid.UUID, q: str) -> list[dict]:
    from searchjob.applications.models import Application
    from searchjob.contacts.models import Contact
    from searchjob.contacts.service import title
    from searchjob.jobs.models import Job

    words = (q or "").lower().split()

    def hit(text: str) -> bool:
        return all(w in text.lower() for w in words)

    out: list[dict] = []
    jobs = {j.id: j for j in session.exec(select(Job).where(Job.profile_id == profile_id, is_listing()))}
    for job in jobs.values():
        label = " — ".join(x for x in ((job.data or {}).get("title"), (job.data or {}).get("company")) if x)
        if label and hit(label):
            out.append({"kind": "job", "id": job.id, "label": label})
    for app in session.exec(select(Application).where(Application.profile_id == profile_id)):
        job = jobs.get(app.job_id)
        label = f"Candidatura: {(job.data or {}).get('title') or 'senza titolo'}" if job else ""
        if label and hit(label):
            out.append({"kind": "application", "id": app.id, "label": label})
    for contact in session.exec(select(Contact).where(Contact.profile_id == profile_id)):
        text = " ".join(str(x) for x in (contact.name, contact.company_name, contact.email, contact.phone) if x)
        if hit(text):
            out.append({"kind": "contact", "id": contact.id, "label": title(contact)})
    return out[:MAX_TARGETS]


def move_links(session: Session, kind: str, old_id: uuid.UUID, new_id: uuid.UUID) -> int:
    """Unione di due destinazioni (es. contatti uniti): i collegamenti passano alla nuova."""
    rows = session.exec(select(NoteLink).where(NoteLink.target_kind == kind, NoteLink.target_id == old_id)).all()
    for row in rows:
        row.target_id = new_id
        session.add(row)
    return len(rows)
