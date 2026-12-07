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
    from searchjob.jobs.sources.jsonld import DomainRateLimiter
    from searchjob.jobs.websearch import DdgsBackend, SearchBackend, WebResult

# Rete e ricerca web per l'indagine online (`inquiry/`): nome → file del modulo, caricato al primo uso
_LAZY = {"DdgsBackend": "websearch", "SearchBackend": "websearch", "WebResult": "websearch",
         "DomainRateLimiter": "sources.jsonld", "is_blocked": "antibot", "without_scripts": "antibot"}


def __getattr__(name: str) -> Any:
    if where := _LAZY.get(name):
        return getattr(importlib.import_module(f"searchjob.jobs.{where}"), name)
    raise AttributeError(f"module 'searchjob.jobs' has no attribute {name!r}")


__all__ = [
    "DdgsBackend",
    "DomainRateLimiter",
    "SearchBackend",
    "WebResult",
    "is_blocked",
    "without_scripts",
    "default_criteria_levels",
    "default_reliability_levels",
    "delete_raw_data",
    "distance_km",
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


def distance_km(comune_a: str | None, comune_b: str | None) -> float | None:
    from searchjob.jobs import geo

    return geo.distance_km(comune_a, comune_b)


def net_monthly(ral: float | None, **kwargs: Any) -> Any:
    from searchjob.jobs import salary

    return salary.net_monthly(ral, **kwargs)
