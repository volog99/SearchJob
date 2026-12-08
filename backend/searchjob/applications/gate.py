"""Cancello dell'invio in due tempi (spec 2026-12-07 §6.1) e interruttore dell'invio automatico (§6.3).

Contratto (tappa C0): tipi e firme. `pre` fa i punti 1–5 (tappa I1a) e 6–7 (fedeltà con la provenienza e
Selezionatore, tappa I1b) prima del claim; `final` (I1b) controlla i campi compilati subito prima del clic
(`final_check`). `auto_send_enabled`: tutti i pezzi (registrati da I11) e «Da solo» acceso; `auto_send_for`: in più
il profilo dell'amministratore, che è l'unico a cambiare l'interruttore."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import inspect
from sqlmodel import Session, select

from searchjob import (  # interfacce pubbliche: aziende; provenienza dei fatti
    companies,
    cv,
)
from searchjob.ai.runner import AllModelsFailed
from searchjob.applications import (
    claims,
    final_check,
    privacy_note,
    redact,
    selector,
    sent_outcome,
)
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.preview import Preview
from searchjob.applications.stops import Block, StopCode
from searchjob.companies.models import Company
from searchjob.core import clock
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.models import User
from searchjob.profiles import AnswerSource, Sheet
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.service import get_settings

# Pezzi che devono esserci prima di inviare da solo (§6.3). Le tappe consegnano il codice; li registra I11, con
# `accensione`. Un percorso nuovo che invia da solo aggiunge qui il suo pezzo e lo registra solo quando è pronto:
# fino ad allora «Da solo» non parte e Impostazioni dice «Invio automatico non ancora disponibile».
REQUIRED_PIECES: frozenset[str] = frozenset({"gate_final", "provenance", "resolve_exact", "selector_on_filled",
                                             "outcome", "preferite", "accensione"})
REGISTERED_PIECES: frozenset[str] = frozenset({
    "gate_final",  # I1b: `final` sui campi compilati, prima di ogni clic che può registrare la candidatura
    "selector_on_filled",  # I1b: il Selezionatore rilegge le risposte libere del modulo
    "provenance",  # I2: fatti con la voce della scheda (`cv.facts_beyond`)
    "preferite",  # I1c: le aziende preferite aspettano il capo
    "resolve_exact",  # I7 e aggancio: in «Da solo» solo profilo, banca esatta, alias confermato o lettera verificata
    "outcome",  # I8: l'esito «incerto» non riparte mai da solo
    "accensione",  # I11: l'interruttore «Da solo» del capo, spento di serie
})
# fermate di `pre` dopo cui la lettera si rifà una volta, con i motivi dopo il primo come istruzioni: il Selezionatore
# (§4.7) e i fatti senza la voce della scheda (§6.5, decisione tecnica di Carlo del 07/12/2026)
REWRITE: frozenset[StopCode] = frozenset({"selezionatore", "fedelta"})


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
    label: str = ""  # la domanda del campo nel modulo (al Selezionatore filtrata per tipo); vuota = non nota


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


MAX_DAILY_CAP = 5  # «Da solo»: il tetto resta tra 1 e 5 al giorno (scelta 2A)
DEFAULT_LIMITS = SendLimits(min_vote=8, daily_cap=3, per_site_gap_min=20, company_wait_days=30, hours=(8, 19))

_NOT_READY = "Invio automatico non ancora disponibile: la candidatura resta da inviare a mano"
EMPTY_PROFILE = "Profilo vuoto: «Da solo» non invia nulla, completa prima il profilo"
# dopo I11: «Da solo» spento dal capo durante un giro o con un task già in coda, o un pezzo nuovo non registrato
SWITCHED_OFF = "Invio automatico spento: la candidatura resta da inviare a mano"
NOT_OWNER = "«Da solo» vale solo per i profili dell'amministratore: la candidatura resta da inviare a mano"
ID_STOP = "Chiede un documento d'identità: «Da solo» non lo allega, invia tu da «Conferma»"
SCAM_STOP = "Possibile truffa: «Da solo» non invia, decidi tu da «Conferma»"
DEAD_STOP = "L'annuncio non è più raggiungibile: verifica che sia ancora attivo"
NO_COMPANY = ("Annuncio senza il nome dell'azienda: «Da solo» non può controllare l'attesa tra due candidature, "
              "invia tu da «Conferma»")
PREFERRED = "Azienda tra le preferite: l'invio aspetta la tua conferma"


def limits_for(session: Session) -> SendLimits:
    """I limiti dell'invio da solo, da un solo punto (§4.1): da Impostazioni; le ore permesse di serie."""
    cfg = get_settings(session)
    return SendLimits(min_vote=cfg.auto_apply_min_vote or DEFAULT_LIMITS.min_vote,
                      daily_cap=min(cfg.auto_apply_daily_cap or DEFAULT_LIMITS.daily_cap, MAX_DAILY_CAP),
                      per_site_gap_min=cfg.auto_apply_site_gap_min,
                      company_wait_days=cfg.auto_apply_company_wait_days, hours=DEFAULT_LIMITS.hours)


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


company_of = _company  # per il sollecito (`followup`)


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
        return _block("azienda_esclusa", f"{company.name}: {reason}")
    return None


def before_prepare(session: Session, profile: Any, job: Job) -> GateVerdict | None:
    """Prima di `quick_apply` in «Da solo»: le stesse letture di `pre` che non chiedono l'anteprima (identità chiesta
    dall'annuncio, truffa, azienda esclusa, mancante o già occupata). Non scrive nulla e non spende token: l'annuncio
    si salta senza segno e senza consumare il tetto del giorno. `None` = si prepara. Il profilo vuoto (§13) per
    primo: nessun token, nessuna candidatura e nessuna notifica a ogni giro."""
    if empty_profile(profile):
        return _block("altro", EMPTY_PROFILE)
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


def _material(session: Session, profile: Any, app: Application, job: Job, shown: Preview) -> GateVerdict | None:
    """Punti 6 e 7 (§6.1) sulla lettera dell'anteprima, senza la firma: fatti con la voce della scheda citata dal
    Copywriter (§6.5), poi il filtro delle frasi fatte e per ultimo il Selezionatore, che costa token (§4.7). Il CV
    ha già passato `check_fidelity` quando è stato fatto."""
    # senza firma e senza saluto: né i contatti del capo né il nome del referente vanno all'AI (I3)
    letter = selector.without_greeting(selector.split_signature(
        shown.body, redact.Known.of(profile), privacy_note.line(session))[0])
    if not letter.strip():
        return None
    sheet = Sheet.model_validate(profile.sheet or {})
    if invented := cv.unsupported(cv.provenance(sheet, cv.align(letter, shown.cited), final_check.ad_words(job))):
        reason, *fixes = final_check.unfaithful("La lettera", invented)
        return GateVerdict(ok=False, reasons=(reason, *fixes), code="fedelta")  # `send_due` la rifà una volta
    judgement = selector.by_rules(letter)
    if judgement is None:
        try:
            judgement = selector.judge(session, profile.id, selector.letter_payload(profile, job, letter))
        except AllModelsFailed:
            return _block("ai_non_disponibile", final_check.AI_DOWN)
    # voto e motivi restano nel registro della candidatura, anche quando passa (§8)
    said = [f"voto {judgement.vote}/10"] if judgement.vote is not None else ["senza voto"]
    session.add(ApplicationEvent(application_id=app.id, kind="selezionatore",
                                 detail=" · ".join([*said, *judgement.weaknesses])))
    session.commit()
    return None if judgement.passes else GateVerdict(ok=False, reasons=judgement.reasons(), code="selezionatore")


def pre(session: Session, profile: Any, app: Application, shown: Preview) -> GateVerdict:
    """Controlli prima di `send_preview` (§6.1). Prima le letture (punti 1, 2, 3, 5), poi la lettera (punti 6–7:
    fedeltà e Selezionatore; con un codice di `REWRITE` `send_due` la rifà una volta), poi la conferma per le
    aziende preferite (§6.6), infine il claim (punto 4), l'unica scrittura: una candidatura fermata da un
    controllo non tiene mai occupata l'azienda."""
    if sent_outcome.blocks_auto(app):  # un invio precedente forse partito: decide il capo (§4.6)
        return _block("esito_incerto", sent_outcome.BLOCKED)
    job = session.get(Job, app.job_id)
    if job is None:
        return _block("annuncio_sparito", "L'annuncio non c'è più")
    company = _company(session, profile, job)
    if (verdict := _checks(session, profile, job, shown, company)) is not None:
        return verdict
    if company is None:  # già fermato da `_checks`; qui solo per i tipi
        return _block("altro", NO_COMPANY)
    if missing_pieces():  # finché manca un pezzo mai un via libera, e il Selezionatore non spende token (§6.3)
        return _block("altro", _NOT_READY)
    if empty_profile(profile):  # profilo vuoto (§13): su ogni canale, prima del Selezionatore che spende token
        return _block("altro", EMPTY_PROFILE)
    if (verdict := _material(session, profile, app, job, shown)) is not None:
        return verdict
    if companies.preferred(session, profile, company):  # ricontrollo subito prima dell'invio (§6.6)
        return GateVerdict(ok=True, reasons=(PREFERRED,), needs_confirmation=True, code="azienda_preferita")
    reason = claims.take(session, profile_id=profile.id, app_id=app.id, company=company.name,
                         company_norm=company.name_norm, fingerprint=job.fingerprint, host=_host(shown),
                         wait_days=limits_for(session).company_wait_days)
    return _block("limite", reason) if reason else GateVerdict(ok=True)


def final(session: Session, app: Application, filled: list[Filled], *, auto: bool) -> Block | None:
    """Controllo subito prima del clic su «Invia» (§6.1): perché non cliccare, `None` = si clicca. Con
    `auto=True` (invio da solo) `source="somiglianza"` o un `ref` vuoto bloccano; un'azienda preferita dà
    `Block("azienda_preferita", …)`: serve la conferma del capo. I controlli sui campi: `final_check.check`."""
    if auto and missing_pieces():
        return Block(code="altro", reason=_NOT_READY)  # da solo non parte nulla finché manca un pezzo (§6.3)
    if auto and sent_outcome.blocks_auto(app):  # esito incerto: mai un secondo invio da solo (§4.6)
        return Block(code="esito_incerto", reason=sent_outcome.BLOCKED)
    profile, job = session.get(Profile, app.profile_id), session.get(Job, app.job_id)
    if profile is None or job is None:
        return Block(code="annuncio_sparito", reason="Annuncio o profilo non più disponibili")
    if auto and not auto_send_enabled(session):  # spento dal capo dopo l'accodamento: il task non clicca
        return Block(code="altro", reason=SWITCHED_OFF)
    if auto and not owner_is_admin(session, profile):  # l'interruttore è dell'amministratore, non di tutti
        return Block(code="altro", reason=NOT_OWNER)
    if auto and empty_profile(profile):  # profilo vuoto: «Da solo» non clicca mai (§13), nemmeno senza campi scritti
        return Block(code="altro", reason=EMPTY_PROFILE)
    if auto and (company := _company(session, profile, job)) is not None \
            and companies.preferred(session, profile, company):  # ricontrollo subito prima del clic (§6.6)
        return Block(code="azienda_preferita", reason=PREFERRED)
    return final_check.check(session, profile, job, filled, auto=auto, app=app)


def _blank(value: Any) -> bool:
    """Nessun dato: `None`, testo di soli spazi, dizionari e liste che contengono solo vuoti."""
    if isinstance(value, dict):
        return all(_blank(v) for v in value.values())
    if isinstance(value, list):
        return all(_blank(v) for v in value)
    return value is None or (isinstance(value, str) and not value.strip())


def missing_pieces() -> frozenset[str]:
    return REQUIRED_PIECES - REGISTERED_PIECES


def live_settings(session: Session) -> AppSettings:
    """Le impostazioni di adesso, rilette dal database: il capo può averle cambiate da un'altra richiesta mentre
    questa sessione ne tiene una copia in memoria (revisione I11)."""
    cfg = get_settings(session)
    if inspect(cfg).persistent:
        session.refresh(cfg)
    return cfg


def auto_send_enabled(session: Session) -> bool:
    """Vero solo con tutti i pezzi registrati e «Da solo» acceso dal capo (§6.3), riletto dal database. Ogni
    percorso che invia da solo lo controlla; gli invii manuali confermati dal capo no."""
    return not missing_pieces() and bool(live_settings(session).auto_apply)


def empty_profile(profile: Any) -> bool:
    """Profilo vuoto (§13): «Da solo» non prepara e non invia nulla, su nessun canale; il clic del capo sì."""
    return _blank(profile.sheet)


def owner_is_admin(session: Session, profile: Any) -> bool:
    """«Da solo» è un interruttore unico, che cambia solo l'amministratore: vale solo per i profili suoi. Un
    interruttore per utente è rimandato (I11)."""
    owner = session.get(User, profile.owner_id)
    return owner is not None and owner.is_active and owner.is_superuser


def auto_send_for(session: Session, profile: Any) -> bool:
    """`auto_send_enabled` per questo profilo: l'interruttore acceso e il profilo dell'amministratore."""
    return auto_send_enabled(session) and owner_is_admin(session, profile)
