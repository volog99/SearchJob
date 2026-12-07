"""Annunci e fonti. Interfaccia per gli altri moduli: qui solo funzioni con import ritardati (gli adattatori delle
fonti importano questo pacchetto)."""

import logging
from collections.abc import Iterable
from typing import Any

# voto 1-10 e livelli dei criteri: funzioni pure senza dipendenze, usate da impostazioni, Pannello e proposte
from searchjob.jobs.levels import default_criteria_levels, default_reliability_levels
from searchjob.jobs.vote import min_score_for_vote, vote_distribution, vote_from_score

__all__ = [
    "clean_text",
    "minimum_status",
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


def net_monthly(ral: float | None, **kwargs: Any) -> Any:
    from searchjob.jobs import salary

    return salary.net_monthly(ral, **kwargs)


def detect_ats(url: str | None) -> tuple[str, str] | None:
    """Sistema di candidatura (Greenhouse, Lever…) e azienda, dal link di un annuncio; None se non lo riconosce."""
    from searchjob.jobs.sources.ats.detect import detect_ats as _detect

    return _detect(url)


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


def find_comune(name: str) -> Any:
    from searchjob.jobs import geo

    return geo.find_comune(name)


def blocked_portals() -> dict[str, Any]:
    from searchjob.jobs import limits

    return limits.blocked_portals()
