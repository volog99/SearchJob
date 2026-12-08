"""Annunci e fonti. Interfaccia per gli altri moduli: qui solo funzioni con import ritardati (gli adattatori delle
fonti importano questo pacchetto)."""

import importlib
import logging
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

# voto 1-10 e livelli dei criteri: funzioni pure senza dipendenze, usate da impostazioni, Pannello e proposte
from searchjob.jobs.levels import default_criteria_levels, default_reliability_levels
from searchjob.jobs.vote import min_score_for_vote, vote_distribution, vote_from_score

if TYPE_CHECKING:  # per i controlli di tipo; a runtime li carica `__getattr__` (import ritardato, errore 636)
    from searchjob.jobs.antibot import is_blocked, without_scripts
    from searchjob.jobs.criteria import agency_of
    from searchjob.jobs.dedup import is_aggregator
    from searchjob.jobs.reviews import similar
    from searchjob.jobs.sources.jsonld import DomainRateLimiter
    from searchjob.jobs.sources.reddit import search_reddit_name
    from searchjob.jobs.staleness import AGE_KINDS, QUALITY_KINDS
    from searchjob.jobs.websearch import DdgsBackend, SearchBackend, WebResult

# Per l'indagine online (`inquiry/`): nome → file del modulo, caricato al primo uso. `find_vat` (T7, `jobs/vat.py`)
# c'è solo dopo l'unione di T7: prima l'import dà `ImportError`, e chi lo usa lo protegge.
_LAZY = {"DdgsBackend": "websearch", "SearchBackend": "websearch", "WebResult": "websearch",
         "DomainRateLimiter": "sources.jsonld", "is_blocked": "antibot", "without_scripts": "antibot",
         "agency_of": "criteria", "is_aggregator": "dedup", "similar": "reviews", "search_reddit_name": "sources.reddit",
         "AGE_KINDS": "staleness", "QUALITY_KINDS": "staleness", "find_vat": "vat"}
# Pagine dirette dell'indagine (tappa N2): filtro di rete del browser, interruttore e lettura di robots.txt, VIES
# (`check_vat` di T7, se c'è: stesso trattamento di `find_vat`)
_LAZY.update({"guard_requests": "webpolicy", "respects_robots": "manual", "robots_for": "manual",
              "check_vat": "vat"})


def __getattr__(name: str) -> Any:
    if where := _LAZY.get(name):
        try:
            module = importlib.import_module(f"searchjob.jobs.{where}")
        except ModuleNotFoundError as exc:  # file non ancora unito (T7): `hasattr` dice di no, `from … import` → ImportError
            if exc.name != f"searchjob.jobs.{where}":
                raise
            raise AttributeError(f"module 'searchjob.jobs' has no attribute {name!r}") from exc
        return getattr(module, name)
    raise AttributeError(f"module 'searchjob.jobs' has no attribute {name!r}")


__all__ = [
    "apply_by_hand",
    "clean_text",
    "compatible_concorsi",
    "minimum_status",
    "AGE_KINDS",
    "QUALITY_KINDS",
    "agency_of",
    "is_aggregator",
    "search_reddit_name",
    "similar",
    "DdgsBackend",
    "DomainRateLimiter",
    "SearchBackend",
    "WebResult",
    "is_blocked",
    "without_scripts",
    "default_criteria_levels",
    "deadline_text",
    "default_reliability_levels",
    "delete_raw_data",
    "detect_ats",
    "blocked_portals",
    "find_comune",
    "due_jobs",
    "distance_km",
    "learning_attention",
    "min_score_for_vote",
    "net_monthly",
    "posting_for_ai",
    "site_key",
    "text_for_ai",
    "vote_distribution",
    "vote_from_score",
]

log = logging.getLogger(__name__)


def delete_raw_data(source_ids: Iterable[Any]) -> None:
    """Cancella i dati grezzi delle fonti eliminate (spec js-formati §6). «Best effort», da chiamare dopo il commit:
    una cartella bloccata non annulla l'eliminazione (la toglie comunque la scadenza di 7 giorni)."""
    from searchjob.jobs import rawdata

    source_ids = list(source_ids)
    for source_id in source_ids:
        try:
            rawdata.delete(source_id)
        except OSError:
            log.warning("Dati grezzi della fonte %s non cancellati", source_id)
    from searchjob.jobs import site_session

    for source_id in source_ids:
        site_session.forget(source_id)  # accesso di «Impara un sito»: esce dalla cassaforte con la fonte


def isco_of_title(title: str | None) -> str | None:
    """Codice ISCO-08 della mansione dal titolo: professione ESCO, altrimenti i nomi ISTAT CP2021 (che ci sono
    sempre); `None` se non si riconosce."""
    from searchjob import classifications
    from searchjob.jobs import esco
    from searchjob.jobs.occupation import normalize_title, occupation

    uri = occupation(title)[0]
    found = next((o.isco for o in esco.occupations() if o.uri == uri), None) if uri else None
    return found or classifications.isco_of_title(normalize_title(title))


BY_HAND_SSO = "Il sito chiede l'accesso con un account esterno (Google, Microsoft…): candidati a mano dal link"
BY_HAND_ACCOUNT = "Il sito chiede di creare un account: «Da solo» non lo fa, candidati a mano dal link"
BY_HAND_PORTAL = "Portale che non accetta candidature automatiche: candidati a mano dal link"
BY_HAND_LINK = "Il link di candidatura non è valido: candidati a mano dall'annuncio"


def apply_by_hand(url: str) -> str | None:
    """Perché il modulo di candidatura di `url` va compilato a mano (spec dell'invio §4.2, scelta 3A), `None` se
    «Da solo» può provarci. Solo il nome del sito, senza rete; i portali valgono accesi o no (la lettura è un'altra
    cosa)."""
    from searchjob.jobs.limits import blocked_portals, listed_domains
    from searchjob.jobs.webpolicy import closed_portal_message, host

    name = host(url or "")
    if not name:
        return BY_HAND_LINK

    def hit(domains: Iterable[str]) -> bool:
        return any(name == d or name.endswith("." + d) for d in domains)

    data = blocked_portals()
    if closed := closed_portal_message(url):
        return closed
    if hit(data["a_mano"]["sso"]):
        return BY_HAND_SSO
    if hit(data["a_mano"]["account"]):
        return BY_HAND_ACCOUNT
    return BY_HAND_PORTAL if hit((*data["delicati"], *listed_domains())) else None


def clean_text(text: str | None) -> tuple[str, list[str]]:
    """Testo scritto da terzi senza testo nascosto, caratteri invisibili e recapiti; più i segnali trovati."""
    from searchjob.jobs import clean

    return clean.clean_text(text)


def minimum_status(text: str, ral: float | None) -> tuple[str, str | None, int | None]:
    """RAL contro il minimo del CCNL citato in `text` (vedi `ccnl.minimum_status`)."""
    from searchjob.jobs import ccnl

    return ccnl.minimum_status(text, ral)


def distance_km(comune_a: str | None, comune_b: str | None) -> float | None:
    from searchjob.jobs import geo

    return geo.distance_km(comune_a, comune_b)


def detect_ats(url: str | None) -> tuple[str, str] | None:
    """(ats, azienda) dall'indirizzo di un modulo, se è di un ATS noto (Greenhouse, Lever…)."""
    from searchjob.jobs.sources.ats.detect import detect_ats as detect

    return detect(url)


def site_key(url: str) -> str:
    """Dominio registrabile di un indirizzo (www.ditta.it e api.ditta.it → ditta.it)."""
    from searchjob.jobs.domains import site_key as key

    return key(url)


def same_site(a: str, b: str) -> bool:
    from searchjob.jobs import domains

    return domains.same_site(a, b)


def is_ats(url: str) -> bool:
    from searchjob.jobs import domains

    return domains.is_ats(url)


def net_monthly(ral: float | None, **kwargs: Any) -> Any:
    from searchjob.jobs import salary

    return salary.net_monthly(ral, **kwargs)


def posting_for_ai(posting: Any, *, max_description: int | None = None) -> dict[str, Any]:
    """Annuncio ripulito per un ruolo AI, senza contatti dell'azienda (`jobs.clean.posting_for_ai`)."""
    from searchjob.jobs import clean

    return clean.posting_for_ai(posting, max_description=max_description)


def learning_attention(session: Any, profile_id: Any) -> list[tuple[str, bool]]:
    """«Impara un sito»: le fonti del profilo che aspettano una risposta o un'anteprima, come (nome, è un'anteprima)."""
    from sqlmodel import col, select

    from searchjob.jobs import site_learning as sl
    from searchjob.jobs.models import Source

    rows = session.exec(select(sl.SiteLearning, Source).join(Source, col(Source.id) == col(sl.SiteLearning.source_id))
                        .where(sl.SiteLearning.profile_id == profile_id)).all()
    return [(src.name or src.kind, row.status == "anteprima") for row, src in rows if sl.needs_attention(row)]


def due_jobs(session: Any, profile: Any, now: Any, days: int | None) -> list[Any]:
    """Annunci salvati o con una bozza in scadenza entro `days` giorni: (giorni mancanti, fine, nome, annuncio)."""
    from searchjob.jobs import deadlines

    return deadlines.due_jobs(session, profile, now, days)


def deadline_text(days: int) -> str:
    """«Scade oggi», «Scade domani», «Scade tra N giorni»."""
    from searchjob.jobs import deadlines

    return deadlines.when(days)


def table_file(name: str, headers: list[str], rows: list[list[Any]], fmt: Any) -> bytes:
    """Tabella in Excel o CSV senza formule eseguibili (per le altre esportazioni)."""
    from searchjob.jobs import export

    return export.table_file(name, headers, rows, fmt)


def text_for_ai(text: str) -> str:
    """Testo libero esterno ripulito per un ruolo AI, senza contatti né referenti (`jobs.clean.clean_text`)."""
    from searchjob.jobs import clean

    return clean.clean_text(text)[0]


def compatible_concorsi(session: Any, profile: Any) -> list[Any]:
    """Concorsi aperti con tutti i requisiti a posto sulla scheda (confronto locale), per scadenza."""
    from searchjob.jobs import concorsi

    return concorsi.list_concorsi(session, profile, concorsi.ConcorsiFilters(scadenza="aperte", esito="ok"))


def find_comune(name: str) -> Any:
    from searchjob.jobs import geo

    return geo.find_comune(name)


def blocked_portals() -> dict[str, Any]:
    from searchjob.jobs import limits

    return limits.blocked_portals()
