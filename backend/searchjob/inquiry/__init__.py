"""Indagine online su chi assume (spec `2026-12-07-indagine-online.md`): raccoglie per soggetto (azienda, agenzia,
selezionatore) ciò che si trova online, lo sintetizza con le fonti e lo salva 30 giorni. Interfaccia per gli altri
moduli: i tipi qui sotto e `service` (`start`, `latest`).

Import ritardati: `searchjob.models` carica `inquiry.models` all'avvio, e i tipi tirano dentro le fonti di annunci
(`jobs.sources`), che a loro volta usano il database: un import diretto qui sarebbe circolare."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from searchjob.inquiry.types import (
        CollectContext,
        Collector,
        Estimate,
        Evidence,
        InquiryOut,
        Report,
        SourceStatus,
        Subject,
    )

__all__ = ["CollectContext", "Collector", "Estimate", "Evidence", "InquiryOut", "Report", "SourceStatus", "Subject"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from searchjob.inquiry import types

        return getattr(types, name)
    raise AttributeError(name)
