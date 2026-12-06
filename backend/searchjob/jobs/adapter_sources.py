"""«Attiva selezionati» per i siti con l'esito `adattatore` (spec js-formati §3): si accende la fonte predefinita del
profilo con quell'adattatore (`jobs/sources/`), senza ricetta né AI. Il sito si cerca nell'elenco
(`catalog/user_sites.yaml`) e l'adattatore si riconosce come nella classificazione, dall'indirizzo o dalla pagina
salvata (redirect, sezione lavoro): mai un adattatore scelto da chi chiama. Per le agenzie si aggiunge solo l'agenzia
scelta a `config["agenzie"]`; una fonte accesa che le legge già tutte (nessun elenco) resta com'è."""

from typing import Any

from sqlmodel import Session

from searchjob import catalog
from searchjob.catalog import UserSite
from searchjob.jobs import site_survey
from searchjob.jobs.find_sources import Activation
from searchjob.jobs.models import Source, clear_off_state

AGENCY = "agency"


def _agencies(source: Source) -> list[str] | None:
    names = source.config.get("agenzie")
    return list(names) if isinstance(names, list) else None


def _verified(site: UserSite) -> str | None:
    """L'adattatore del sito, se la classificazione lo riconosce ancora (indirizzo o pagina salvata)."""
    if site.outcome != "adattatore" or not site.adapter:
        return None
    return site.adapter if site_survey.dedicated_adapter(site, site.page) == site.adapter else None


def _agency_key(site: UserSite) -> str | None:
    return next(filter(None, (site_survey.agency_key(url) for url in (site.page, site.address) if url)), None)


def activate_adapter(session: Session, profile_id: Any, address: str, adapter: str | None) -> Activation:
    """Accende la fonte dell'adattatore dedicato al sito dell'elenco con questo indirizzo."""
    from searchjob.jobs.sources import ensure_default_sources

    site = next((s for s in catalog.user_sites() if s.address == address), None)
    verified = _verified(site) if site is not None else None
    key = _agency_key(site) if site is not None and verified == AGENCY else None
    if site is None or verified is None or verified != adapter or (verified == AGENCY and key is None):
        return Activation(address, "non_trovata", reason="Nessun lettore dedicato di SearchJob per questo sito")
    source = next((s for s in ensure_default_sources(session, profile_id) if s.kind == verified), None)
    if source is None:
        return Activation(address, "non_trovata", reason=f"Il lettore «{verified}» non è tra le fonti di SearchJob")
    if key is not None:
        names = _agencies(source)
        if names is None and source.status != "attiva":
            names = []  # spenta senza elenco: si legge solo l'agenzia scelta, non tutte
        if names is not None and key not in names:
            names.append(key)  # spenta con un elenco: le agenzie già scelte restano
        if names is not None:
            source.config = {**source.config, "agenzie": names}
    clear_off_state(source)
    source.status = "attiva"
    session.add(source)
    session.commit()
    return Activation(address, source.status, source.id)


def adapter_status(sources: list[Source], site: UserSite) -> str | None:
    """Stato da mostrare in «Dal tuo elenco» per un sito letto da un adattatore: «attiva» se lo legge già."""
    adapter = _verified(site)
    source = next((s for s in sources if s.kind == adapter), None)
    if adapter is None or source is None or source.status != "attiva":
        return None
    if adapter == AGENCY:
        names = _agencies(source)
        return "attiva" if names is None or _agency_key(site) in names else None
    return "attiva"
