"""«Attiva selezionati» per i siti con l'esito `adattatore` (spec js-formati §3): si accende la fonte predefinita del
profilo con quell'adattatore (`jobs/sources/`), senza ricetta né AI. Per le agenzie si aggiunge solo l'agenzia scelta
a `config["agenzie"]`; una fonte che le legge già tutte (nessun elenco) resta com'è."""

from typing import Any

from sqlmodel import Session

from searchjob.jobs import site_survey
from searchjob.jobs.find_sources import Activation
from searchjob.jobs.models import Source

AGENCY = "agency"


def _agencies(source: Source) -> list[str] | None:
    names = source.config.get("agenzie")
    return list(names) if isinstance(names, list) else None


def activate_adapter(session: Session, profile_id: Any, address: str, adapter: str | None) -> Activation:
    """Accende la fonte dell'adattatore dedicato a `address`; mai un adattatore che non copre quel sito."""
    from searchjob.jobs.sources import ensure_default_sources

    key = site_survey.agency_key(address) if adapter == AGENCY else None
    if not adapter or not site_survey.covers(address, adapter) or (adapter == AGENCY and key is None):
        return Activation(address, "non_trovata", reason="Nessun lettore dedicato di SearchJob per questo sito")
    source = next((s for s in ensure_default_sources(session, profile_id) if s.kind == adapter), None)
    if source is None:
        return Activation(address, "non_trovata", reason=f"Il lettore «{adapter}» non è tra le fonti di SearchJob")
    if key is not None:
        names = _agencies(source)
        if source.status != "attiva":
            names = [key]  # spenta: si legge solo l'agenzia scelta
        elif names is not None and key not in names:
            names.append(key)
        if names is not None:
            source.config = {**source.config, "agenzie": names}
    source.status = "attiva"
    session.add(source)
    session.commit()
    return Activation(address, source.status, source.id)


def adapter_status(sources: list[Source], address: str | None, adapter: str | None) -> str | None:
    """Stato da mostrare in «Dal tuo elenco» per un sito letto da un adattatore: «attiva» se lo legge già."""
    source = next((s for s in sources if s.kind == adapter), None)
    if not address or source is None or source.status != "attiva":
        return None
    if adapter == AGENCY:
        names = _agencies(source)
        return "attiva" if names is None or site_survey.agency_key(address) in names else None
    return "attiva"
