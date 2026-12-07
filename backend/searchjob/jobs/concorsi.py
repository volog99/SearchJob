"""Vista Concorsi (spec funzioni prima del collaudo §2.8, T9): i bandi di inPA e della Gazzetta Ufficiale con i
requisiti d'accesso confrontati con la scheda.

Il confronto è solo locale (`requirements_check`): età, cittadinanza e albi non lasciano il PC e nessuna riga della
vista porta la data di nascita o l'età. Il PDF del bando, scaricato a mano dall'utente, si legge sul PC con le regole;
«Leggi i requisiti con l'AI» manda all'Estrattore solo il testo del bando (pubblico), mai dati del profilo."""

import io
import uuid
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.core import clock
from searchjob.jobs.contacts import strip_people
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.requirements import extract_concorso_requirements
from searchjob.jobs.requirements_check import Status, check_requirement
from searchjob.privacy import Data, sanitize_external
from searchjob.profiles import Sheet

SOURCES = ("inpa", "gu_concorsi")
MAX_PDF_PAGES = 40
MAX_TEXT = 12_000  # testo del bando salvato per «Leggi con l'AI» e inviato al massimo
MIN_TEXT = 80
KINDS = ("titolo", "eta", "cittadinanza", "albo", "patente", "lingua", "esperienza", "abilitazione")
NOT_READABLE = "Il PDF non si legge: scaricalo di nuovo dal sito del bando e riprova."
NO_TEXT = "Il PDF non contiene testo (forse è una scansione): leggi i requisiti sul bando."
TOO_SHORT = "Il testo del bando è troppo breve: carica il PDF del bando e riprova."
Fonte = Literal["pagina", "pdf", "ai"]


class ConcorsoError(Exception):
    """Un bando che non si può leggere: il messaggio è già in italiano per l'utente (regola 165)."""


class ConcorsoRequisito(BaseModel):
    tipo: str
    valore: str
    stato: Status
    fonte: Fonte


class ConcorsoRow(BaseModel):
    job_id: uuid.UUID
    ente: str | None
    titolo: str | None
    scadenza: str | None
    url: str | None
    fonte: str
    requisiti: list[ConcorsoRequisito]
    esito: Status
    seguito: bool  # «Segui» = annuncio salvato: scadenza negli avvisi e nel calendario
    valutato: bool  # c'è la valutazione: si può seguire
    pdf: bool  # PDF del bando già letto
    ai_letto: bool
    ai_possibile: bool  # le regole non hanno trovato requisiti e c'è testo da leggere


class ConcorsiFilters(BaseModel):
    scadenza: Literal["aperte", "7", "30", "tutte"] = "aperte"
    esito: Status | None = None


def _outcome(reqs: list[ConcorsoRequisito]) -> Status:
    states = {r.stato for r in reqs}
    if "missing" in states:
        return "missing"
    return "ok" if states == {"ok"} else "unknown"


def _page_text(posting: JobPosting) -> str:
    return "\n".join(x for x in (posting.title, posting.description, *posting.requirements) if x)


def _deadline(raw: Any) -> date | None:
    try:
        return date.fromisoformat(str(raw)[:10]) if raw else None
    except ValueError:
        return None


def _requirements(job: Job, sheet: Sheet, today: date) -> list[ConcorsoRequisito]:
    saved = (job.data or {}).get("concorso") or {}
    deadline = _deadline((job.data or {}).get("expires_at"))
    on = max(today, deadline) if deadline else today  # i requisiti valgono alla scadenza delle domande
    found: dict[tuple[str, str], ConcorsoRequisito] = {}
    groups: list[tuple[Fonte, list[dict[str, Any]]]] = [
        ("pagina", extract_concorso_requirements(_page_text(JobPosting(**(job.data or {}))))),
        ("pdf", saved.get("requisiti_pdf") or []), ("ai", saved.get("requisiti_ai") or [])]
    for fonte, reqs in groups:
        for req in reqs:
            key = (str(req.get("tipo")), str(req.get("valore") or "").lower())
            if key[0] in KINDS and key[1] and key not in found:
                found[key] = ConcorsoRequisito(tipo=key[0], valore=str(req["valore"]), fonte=fonte,
                                               stato=check_requirement(req, sheet, today=on))
    return list(found.values())


def _row(job: Job, match: JobMatch | None, sheet: Sheet, today: date) -> ConcorsoRow:
    data, saved = job.data or {}, (job.data or {}).get("concorso") or {}
    reqs = _requirements(job, sheet, today)
    text = saved.get("testo_pdf") or _page_text(JobPosting(**data))
    return ConcorsoRow(job_id=job.id, ente=data.get("company"), titolo=data.get("title"),
                       scadenza=data.get("expires_at"), url=job.url or data.get("url"), fonte=job.source,
                       requisiti=reqs, esito=_outcome(reqs), seguito=bool(match and match.status == "salvato"),
                       valutato=match is not None, pdf=bool(saved.get("requisiti_pdf") is not None),
                       ai_letto="requisiti_ai" in saved,
                       ai_possibile=not reqs and "requisiti_ai" not in saved and len(text.strip()) >= MIN_TEXT)


def _in_window(deadline: str | None, which: str, today: date) -> bool:
    if which == "tutte":
        return True
    day = _deadline(deadline)
    if day is None:
        return which == "aperte"  # senza scadenza scritta (o illeggibile): resta fra le aperte
    if day < today:
        return False
    return which == "aperte" or day <= today + timedelta(days=int(which))


def list_concorsi(session: Session, profile: Any, filters: ConcorsiFilters) -> list[ConcorsoRow]:
    today = clock.today_rome()
    sheet = Sheet.model_validate(profile.sheet or {})
    jobs = [j for j in session.exec(select(Job).where(Job.profile_id == profile.id, col(Job.source).in_(SOURCES)))
            if _in_window((j.data or {}).get("expires_at"), filters.scadenza, today)]  # prima delle righe: costano
    matches = {m.job_id: m for m in session.exec(select(JobMatch).where(JobMatch.profile_id == profile.id,
                                                                         col(JobMatch.job_id).in_([j.id for j in jobs])))}
    rows = [_row(j, matches.get(j.id), sheet, today) for j in jobs
            if (m := matches.get(j.id)) is None or m.status != "scartato"]
    rows = [r for r in rows if filters.esito is None or r.esito == filters.esito]
    return sorted(rows, key=lambda r: (r.scadenza is None, r.scadenza or ""))


def _own_job(session: Session, profile: Any, job_id: uuid.UUID) -> Job:
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id or job.source not in SOURCES:
        raise LookupError("Concorso non trovato")
    return job


def _one_row(session: Session, profile: Any, job: Job) -> ConcorsoRow:
    return _row(job, session.get(JobMatch, job.id), Sheet.model_validate(profile.sheet or {}), clock.today_rome())


def _save(session: Session, job: Job, *, drop: tuple[str, ...] = (), **values: Any) -> None:
    data = dict(job.data or {})
    kept = {k: v for k, v in (data.get("concorso") or {}).items() if k not in drop}
    data["concorso"] = {**kept, **values}
    job.data = data  # un dizionario nuovo: la colonna JSON si salva solo se cambia l'oggetto
    session.add(job)
    session.commit()
    session.refresh(job)


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:MAX_PDF_PAGES])
    except Exception:  # noqa: BLE001 - PDF rotto, cifrato o non PDF: un messaggio per l'utente
        raise ConcorsoError(NOT_READABLE) from None
    if not text.strip():
        raise ConcorsoError(NO_TEXT)
    return text


def read_pdf(session: Session, profile: Any, job_id: uuid.UUID, data: bytes) -> ConcorsoRow:
    """«Carica il PDF del bando»: letto sul PC con le regole; il file non si conserva, solo requisiti e testo."""
    job = _own_job(session, profile, job_id)
    text = _pdf_text(data)
    clean = sanitize_external(text)[0][:MAX_TEXT]
    # un PDF nuovo è un altro testo: la lettura con l'AI del testo di prima non vale più
    _save(session, job, drop=("requisiti_ai",), requisiti_pdf=extract_concorso_requirements(text), testo_pdf=clean)
    return _one_row(session, profile, job)


def read_with_ai(session: Session, profile: Any, job_id: uuid.UUID) -> ConcorsoRow:
    """Solo al clic e una volta per bando: all'Estrattore va il testo del bando (pubblico, ripulito e senza nomi di
    persone; `run_role` lo pseudonimizza verso il cloud), mai la scheda. Il confronto resta in locale."""
    from searchjob.ai.runner import run_role

    job = _own_job(session, profile, job_id)
    saved = (job.data or {}).get("concorso") or {}
    if "requisiti_ai" in saved:
        return _one_row(session, profile, job)  # già letto: non si paga due volte
    posting = JobPosting(**(job.data or {}))
    raw = saved.get("testo_pdf") or _page_text(posting)
    text = strip_people(sanitize_external(raw)[0])[:MAX_TEXT]
    if len(text.strip()) < MIN_TEXT:
        raise ConcorsoError(TOO_SHORT)
    out = run_role("estrattore", {"compito": "requisiti_bando", "titolo": sanitize_external(posting.title or "")[0], "testo": text},
                   profile_id=profile.id, session=session, skills=["requisiti_bando"],
                   # il PDF l'ha caricato l'utente (potrebbe essere una domanda compilata): testo personale
                   data=Data.PERSONAL_TEXT if saved.get("testo_pdf") else Data.PUBLIC_TEXT)
    reqs = [{"tipo": r["tipo"], "valore": str(r["valore"]).strip()[:120], "obbligatorio": True}
            for r in out.get("requisiti") or [] if isinstance(r, dict) and r.get("tipo") in KINDS
            and str(r.get("valore") or "").strip()]
    _save(session, job, requisiti_ai=reqs)
    return _one_row(session, profile, job)
