"""Cancello dell'invio in due tempi (spec 2026-12-07 §6.1) e interruttore dell'invio automatico (§6.3).

Contratto (tappa C0): tipi e firme. `pre` fa i punti 1–5 (tappa I1a); i punti 6–7 (fedeltà con la provenienza e
selezionatore) li aggiungono I1b e I2, prima del claim. `final` arriva in I1b e fino ad allora blocca.
`auto_send_enabled` resta spento finché I11 non registra tutti i pezzi."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from sqlmodel import Session, select

from searchjob import companies  # interfaccia pubblica: nome, escluse, preferite
from searchjob.applications import claims
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.applications.stops import Block, StopCode
from searchjob.companies.models import Company
from searchjob.core import clock
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.profiles import AnswerSource
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

# Pezzi che devono esserci prima di inviare da solo; li registra solo I11 (§6.3), le tappe consegnano il codice.
REQUIRED_PIECES: frozenset[str] = frozenset({"gate_final", "provenance", "resolve_exact", "selector_on_filled",
                                             "outcome", "preferite", "accensione"})
REGISTERED_PIECES: frozenset[str] = frozenset()


@dataclass(frozen=True)
class GateVerdict:
    """`ok=False` blocca, con i motivi e il codice. `needs_confirmation`: tutto pronto, ma decide il capo (codice
    `azienda_preferita`): non è un blocco, ma da solo non parte nulla."""
    ok: bool
    reasons: tuple[str, ...] = ()
    needs_confirmation: bool = False
    code: StopCode | None = None

    def __post_init__(self) -> None:
        if not self.ok and not self.reasons:
            raise ValueError("un blocco senza motivo non si vede")
        if (not self.ok or self.needs_confirmation) and self.code is None:
            raise ValueError("una fermata senza codice non si conta in «Andamento»")


def may_send(verdict: GateVerdict) -> bool:
    """Si invia da solo solo con un verdetto positivo che non chiede la conferma del capo."""
    return verdict.ok and not verdict.needs_confirmation


@dataclass(frozen=True)
class Filled:
    """Un campo compilato nel modulo, con la provenienza del valore (§6.1). I file non vanno mai all'AI."""
    canonical: str
    text: str
    source: AnswerSource
    ref: str  # da dove viene (come `Resolved.ref`); vuoto = nessuna prova, in «Da solo» blocca
    file: bool = False


# `before_submit(filled) -> Block | None` (§4.4): perché non cliccare, `None` = si clicca. Il cambio di firma nel
# codice esistente (`forms/run.py`, `forms/agent.py`) lo fa solo I1b.
BeforeSubmit = Callable[[list[Filled]], Block | None]


@dataclass(frozen=True)
class SendLimits:
    min_vote: int
    daily_cap: int
    per_site_gap_min: int  # minuti tra due invii allo stesso host
    company_wait_days: int  # giorni tra due candidature alla stessa azienda
    hours: tuple[int, int]  # ore permesse nei giorni feriali: dalle, alle


DEFAULT_LIMITS = SendLimits(min_vote=8, daily_cap=3, per_site_gap_min=20, company_wait_days=30, hours=(8, 19))

_NOT_READY = "Invio automatico non ancora disponibile: la candidatura resta da inviare a mano"
ID_STOP = "Chiede un documento d'identità: «Da solo» non lo allega, invia tu da «Conferma»"
SCAM_STOP = "Possibile truffa: «Da solo» non invia, decidi tu da «Conferma»"
DEAD_STOP = "L'annuncio non è più raggiungibile: verifica che sia ancora attivo"
NO_COMPANY = ("Annuncio senza il nome dell'azienda: «Da solo» non può controllare l'attesa tra due candidature, "
              "invia tu da «Conferma»")
PREFERRED = "Azienda tra le preferite: l'invio aspetta la tua conferma"


def limits_for(session: Session) -> SendLimits:
    """I limiti dell'invio da solo, da un solo punto (§4.1): voto e tetto da Impostazioni, il resto di serie."""
    cfg = get_settings(session)
    return SendLimits(min_vote=cfg.auto_apply_min_vote or DEFAULT_LIMITS.min_vote,
                      daily_cap=cfg.auto_apply_daily_cap or DEFAULT_LIMITS.daily_cap,
                      per_site_gap_min=DEFAULT_LIMITS.per_site_gap_min,
                      company_wait_days=DEFAULT_LIMITS.company_wait_days, hours=DEFAULT_LIMITS.hours)


def in_hours(limits: SendLimits, now: datetime | None = None) -> bool:
    """Ore permesse (§4.1): giorni feriali, dalle `hours[0]` alle `hours[1]` (escluse), ora di Roma."""
    now = (now or datetime.now(clock.ROME)).astimezone(clock.ROME)
    start, end = limits.hours
    return now.weekday() < 5 and start <= now.hour < end


def _block(code: StopCode, reason: str) -> GateVerdict:
    return GateVerdict(ok=False, reasons=(reason,), code=code)


def _company(session: Session, profile: Any, job: Job) -> Company | None:
    """L'azienda dell'annuncio: quella salvata nel profilo con lo stesso nome, o una provvisoria (mai salvata)."""
    name = ((job.data or {}).get("company") or "").strip()
    norm = companies.normalize_name(name)
    if not norm:
        return None
    saved = session.exec(select(Company).where(Company.profile_id == profile.id, Company.name_norm == norm)).first()
    return saved or Company(profile_id=profile.id, name=name, name_norm=norm)


def _host(shown: Preview) -> str:
    """Il sito del modulo o il dominio dell'email: serve al ritmo per sito (§6.3)."""
    target = shown.recipient or ""
    host = target.rpartition("@")[2] if shown.channel == "email" else (urlsplit(target).hostname or "")
    return host.lower().removeprefix("www.")


def _identity(job: Job, shown: Preview) -> bool:
    """Documento d'identità allegato (email, «Riprova» con i documenti scelti) o chiesto dall'annuncio (ogni canale)."""
    return bool(shown.identity_document_ids or "identita" in shown.kinds or qa.ID_REQUEST.search(_job_text(job)))


def _job_text(job: Job) -> str:
    posting = JobPosting.model_validate(job.data or {})
    return " ".join(x for x in (job.raw_text, posting.description) if x)


def _reads(session: Session, profile: Any, job: Job, company: Company | None) -> GateVerdict | None:
    """Punti 2 e 3 e l'azienda mancante: solo letture del database, senza rete."""
    match = session.get(JobMatch, job.id)
    if match is not None and match.scam_flags:
        return _block("truffa", SCAM_STOP)
    if company is None:
        return _block("altro", NO_COMPANY)
    # l'attesa tra due candidature alla stessa azienda è del claim (punto 4), con la sua finestra
    if reason := companies.excluded(session, profile, company, job_applications=False):
        return _block("altro", f"{company.name}: {reason}")
    return None


def before_prepare(session: Session, profile: Any, job: Job) -> GateVerdict | None:
    """Prima di `quick_apply` in «Da solo»: le stesse letture di `pre` che non chiedono l'anteprima (identità chiesta
    dall'annuncio, truffa, azienda esclusa, mancante o già occupata). Non scrive nulla e non spende token: l'annuncio
    si salta senza segno e senza consumare il tetto del giorno. `None` = si prepara."""
    if qa.ID_REQUEST.search(_job_text(job)):
        return _block("documento_identita", ID_STOP)
    company = _company(session, profile, job)
    if (verdict := _reads(session, profile, job, company)) is not None or company is None:
        return verdict
    wait = limits_for(session).company_wait_days
    if claims.held(session, profile_id=profile.id, company_norm=company.name_norm, fingerprint=job.fingerprint,
                   wait_days=wait):
        return _block("limite", claims.busy_reason(company.name, wait))
    return None


def _checks(session: Session, profile: Any, job: Job, shown: Preview, company: Company | None) -> GateVerdict | None:
    """Punti 1, 2, 3 e 5 (solo letture), dal più economico; il link (rete) per ultimo."""
    if _identity(job, shown):
        return _block("documento_identita", ID_STOP)
    if (verdict := _reads(session, profile, job, company)) is not None:
        return verdict
    posting = JobPosting.model_validate(job.data or {})
    url = job.url or posting.apply_url
    if url and not qa.link_checker(url):
        return _block("annuncio_sparito", DEAD_STOP)
    return None


def pre(session: Session, profile: Any, app: Application, shown: Preview) -> GateVerdict:
    """Controlli prima di `send_preview` (§6.1). Prima le letture (punti 1, 2, 3, 5; poi 6–7 dalle tappe I1b e I2),
    poi la conferma per le aziende preferite (§6.6), infine il claim (punto 4), l'unica scrittura: una candidatura
    fermata da un controllo non tiene mai occupata l'azienda."""
    job = session.get(Job, app.job_id)
    if job is None:
        return _block("annuncio_sparito", "L'annuncio non c'è più")
    company = _company(session, profile, job)
    if (verdict := _checks(session, profile, job, shown, company)) is not None:
        return verdict
    if company is None:  # già fermato da `_checks`; qui solo per i tipi
        return _block("altro", NO_COMPANY)
    if companies.preferred(session, profile, company):  # ricontrollo subito prima dell'invio (§6.6)
        return GateVerdict(ok=True, reasons=(PREFERRED,), needs_confirmation=True, code="azienda_preferita")
    if missing_pieces():  # i punti 6–7 non ci sono ancora: mai un via libera, nemmeno se chiamato per sbaglio
        return _block("altro", _NOT_READY)
    reason = claims.take(session, profile_id=profile.id, app_id=app.id, company=company.name,
                         company_norm=company.name_norm, fingerprint=job.fingerprint, host=_host(shown),
                         wait_days=limits_for(session).company_wait_days)
    return _block("limite", reason) if reason else GateVerdict(ok=True)


def _preferred_app(session: Session, app: Application) -> bool:
    """L'azienda della candidatura è tra le preferite adesso (§6.6)."""
    profile, job = session.get(Profile, app.profile_id), session.get(Job, app.job_id)
    company = _company(session, profile, job) if profile and job else None
    return company is not None and companies.preferred(session, profile, company)


def final(session: Session, app: Application, filled: list[Filled], *,  # noqa: ARG001 - firma del contratto C0
          auto: bool) -> Block | None:
    """Controllo subito prima del clic su «Invia» (§6.1): perché non cliccare, `None` = si clicca. Con
    `auto=True` (invio da solo) `source="somiglianza"` o un `ref` vuoto bloccano; un'azienda preferita dà
    `Block("azienda_preferita", …)`: serve la conferma del capo. Le preferite ci sono già (I1c); per il resto non clicca mai: la logica è di I1b."""
    if auto and _preferred_app(session, app):
        return Block(code="azienda_preferita", reason=PREFERRED)
    return Block(code="altro", reason=_NOT_READY)


def missing_pieces() -> frozenset[str]:
    return REQUIRED_PIECES - REGISTERED_PIECES


def auto_send_enabled(session: Session) -> bool:
    """Vero solo con tutti i pezzi registrati e «Da solo» acceso dal capo (§6.3). Ogni percorso che invia da
    solo lo controlla; gli invii manuali confermati dal capo no."""
    return not missing_pieces() and get_settings(session).auto_apply
