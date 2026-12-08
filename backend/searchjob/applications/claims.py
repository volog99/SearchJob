"""Claim dell'invio automatico (spec dell'invio §6.1 punto 4 e §6.3): una riga per candidatura messa in coda.

Il controllo «questa azienda è libera?» e la scrittura della riga stanno nella stessa transazione presa con
`BEGIN IMMEDIATE`: due processi (o un task che riparte) non passano insieme. Un indice unico parziale su
`(profile_id, company_norm)` con `active` acceso fa da rete. `active` si spegne alla scadenza della finestra di
attesa (il tempo non si scrive come vincolo SQL) o quando l'invio non è partito affatto (`release`).
La riga tiene anche il sito di destinazione: il ritmo per sito (`pace_wait`) si legge da qui."""

import uuid
from datetime import UTC, datetime, timedelta

from rapidfuzz import fuzz
from sqlalchemy import Index, and_, or_, text, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlmodel import Field, Session, SQLModel, col, select

from searchjob.applications.models import Application
from searchjob.applications.preview import KIND as PREVIEW
from searchjob.companies import SIMILAR, normalize_name
from searchjob.jobs.models import Job

MAX_HAMMING = 3  # come `jobs.dedup.near_duplicate`: stesso annuncio con poche parole diverse

# Candidature che tengono occupata l'azienda (§6.1): in corso, in anteprima, in attesa o con esito incerto; più
# quelle inviate nella finestra (deviazione: lo spec non le cita, ma due candidature alla stessa azienda in 30 giorni
# sono proprio ciò che l'attesa evita).
OCCUPYING = ("preparazione", "in_compilazione", PREVIEW, "pronta", "in_attesa", "incerto")
BUSY_DB = "Database occupato da un altro lavoro: «Da solo» riprova al giro dopo, oppure invia tu da «Conferma»"


class SendClaim(SQLModel, table=True):
    __tablename__ = "send_claim"
    __table_args__ = (Index("uq_send_claim_company_active", "profile_id", "company_norm", unique=True,
                            sqlite_where=text("active = 1"), postgresql_where=text("active")),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    application_id: uuid.UUID = Field(foreign_key="application.id", index=True, ondelete="CASCADE")
    company_norm: str = Field(max_length=300)
    host: str = Field(default="", max_length=255)  # sito o dominio dell'email di destinazione
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    active: bool = True


def _like(a: str, b: str) -> bool:
    """Stesso riconoscimento del nome di `companies.exclusions.excluded`."""
    return bool(a and b) and fuzz.ratio(a, b) >= SIMILAR


def _unsigned(h: int | None) -> int:
    return (h + (1 << 64) if h < 0 else h) if h else 0  # `Job.fingerprint` è salvata con segno (SQLite)


def _same_posting(a: int | None, b: int | None) -> bool:
    """Lo stesso annuncio su un altro portale (§6.1): impronte SimHash vicine. Il nome dell'azienda e il titolo da
    soli sono troppo corti per un'impronta (`jobs.dedup.simhash` vuole 200 caratteri): si usa quella della
    descrizione, salvata con l'annuncio."""
    x, y = _unsigned(a), _unsigned(b)
    return bool(x and y) and (x ^ y).bit_count() <= MAX_HAMMING


def _begin_immediate(session: Session) -> None:
    """Come `jobs/contacts.py`: la transazione si apre con IMMEDIATE, così la scrittura si prende subito (con
    l'attesa di `busy_timeout`) e la lettura che segue vede già tutto ciò che un altro processo ha scritto."""
    conn = session.connection()
    raw = conn.connection.dbapi_connection
    if conn.dialect.name == "sqlite" and raw is not None and not getattr(raw, "in_transaction", True):
        conn.exec_driver_sql("BEGIN IMMEDIATE")


def _occupied(session: Session, profile_id: uuid.UUID, app_id: uuid.UUID | None, company_norm: str,
              fingerprint: int | None, since: datetime) -> bool:
    claims = session.exec(select(SendClaim.company_norm).where(
        SendClaim.profile_id == profile_id, col(SendClaim.active).is_(True), SendClaim.created_at >= since)).all()
    if any(_like(c, company_norm) for c in claims):
        return True
    query = (select(Job.data, Job.fingerprint).join(Application, col(Application.job_id) == col(Job.id))
             .where(Application.profile_id == profile_id,
                    or_(and_(col(Application.status).in_(OCCUPYING), col(Application.updated_at) >= since),
                        col(Application.sent_at) >= since)))
    if app_id is not None:  # la candidatura stessa non occupa la sua azienda
        query = query.where(Application.id != app_id)
    return any(_like(normalize_name((data or {}).get("company") or ""), company_norm)
               or _same_posting(fp, fingerprint) for data, fp in session.exec(query).all())


def busy_reason(company: str, wait_days: int) -> str:
    return (f"Già una candidatura a {company} negli ultimi {wait_days} giorni: «Da solo» non ne manda un'altra, "
            "invia tu da «Conferma» se vuoi")


def held(session: Session, *, profile_id: uuid.UUID, company_norm: str, fingerprint: int | None, wait_days: int,
         now: datetime | None = None) -> bool:
    """Solo lettura, prima di preparare (nessun token speso per un'azienda già occupata). Fa fede `take`."""
    since = (now or datetime.now(UTC)) - timedelta(days=wait_days)
    return _occupied(session, profile_id, None, company_norm, fingerprint, since)


def take(session: Session, *, profile_id: uuid.UUID, app_id: uuid.UUID, company: str, company_norm: str,
         fingerprint: int | None, host: str, wait_days: int, now: datetime | None = None) -> str | None:
    """Prende l'azienda per questa candidatura: `None` = presa, altrimenti il motivo (per il capo) per cui no.
    La lettura viene prima di ogni scrittura: solo `BEGIN IMMEDIATE` impedisce a due processi di leggere insieme."""
    now = now or datetime.now(UTC)
    since = now - timedelta(days=wait_days)
    session.commit()  # BEGIN IMMEDIATE dev'essere il primo comando della transazione
    try:
        _begin_immediate(session)
        if _occupied(session, profile_id, app_id, company_norm, fingerprint, since):
            session.rollback()
            return busy_reason(company, wait_days)
        session.execute(update(SendClaim).where(  # finestra scaduta: la riga non occupa più l'azienda
            col(SendClaim.profile_id) == profile_id, col(SendClaim.company_norm) == company_norm,
            col(SendClaim.active).is_(True), col(SendClaim.created_at) < since).values(active=False))
        session.add(SendClaim(profile_id=profile_id, application_id=app_id, company_norm=company_norm, host=host,
                              created_at=now))
        session.commit()
    except IntegrityError:  # l'indice unico: un altro processo l'ha presa un attimo prima
        session.rollback()
        return f"Una candidatura a {company} è già in corso: «Da solo» non ne manda un'altra"
    except OperationalError:
        session.rollback()
        return BUSY_DB
    except BaseException:  # mai la scrittura presa e lasciata aperta: bloccherebbe gli altri processi
        session.rollback()
        raise
    return None


def release(session: Session, app_id: uuid.UUID) -> None:
    """L'invio non è partito affatto: l'azienda torna libera (un invio forse partito non la libera mai)."""
    session.execute(update(SendClaim).where(col(SendClaim.application_id) == app_id).values(active=False))
    session.commit()


def pace_wait(session: Session, profile_id: uuid.UUID, host: str, gap_min: int, *, app_id: uuid.UUID | None = None,
              now: datetime | None = None) -> timedelta | None:
    """Quanto aspettare prima di aprire il sito (`None` = subito): almeno `gap_min` minuti tra due invii allo
    stesso host (§6.3). Lo usa il modulo prima di aprire il browser (tappa I4b)."""
    if not host or gap_min <= 0:
        return None
    now = now or datetime.now(UTC)
    query = select(SendClaim.created_at).where(SendClaim.profile_id == profile_id, SendClaim.host == host,
                                               SendClaim.created_at > now - timedelta(minutes=gap_min))
    if app_id is not None:  # il proprio claim non fa aspettare, né quelli messi in coda dopo il proprio (I4b): due
        query = query.where(SendClaim.application_id != app_id)  # moduli in coda insieme non si aspettano a vicenda
        own = session.exec(select(SendClaim.created_at).where(SendClaim.application_id == app_id)
                           .order_by(col(SendClaim.created_at).desc())).first()
        if own is not None:
            query = query.where(SendClaim.created_at < own)
    last = session.exec(query.order_by(col(SendClaim.created_at).desc())).first()
    if last is None:
        return None
    last = last if last.tzinfo else last.replace(tzinfo=UTC)
    return last + timedelta(minutes=gap_min) - now
