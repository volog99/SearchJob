"""Modello predefinito di un ruolo quando è davvero installato (tappa N1: NuExtract per l'Estrattore).

I punteggi del catalogo non lo scelgono (è specializzato): vince solo se l'ultima «Verifica» di un collegamento Ollama
lo ha elencato. Mai verificato o non più disponibile: resta la raccomandazione di sempre. Una scelta fissa salvata
resta la prima della catena.
"""

from collections.abc import Iterable

from sqlmodel import Session

from searchjob.ai.catalog import load_catalog
from searchjob.ai.models import ProviderConnection
from searchjob.ai.recommend import Recommendation
from searchjob.core.keys_models import KeyStatus

PREFERRED = {"estrattore": "nuextract3-searchjob:latest"}  # solo Ollama: l'adattatore del suo formato è lì


def connections(session: Session, role: str, conns: Iterable[ProviderConnection]) -> list[ProviderConnection]:
    """I collegamenti Ollama su cui il modello predefinito del ruolo è installato."""
    model = PREFERRED.get(role)
    if not model:
        return []
    out = []
    for conn in conns:
        status = session.get(KeyStatus, str(conn.id)) if conn.provider == "ollama" else None
        if status and any(o.get("id") == model and o.get("ok") is True for o in status.offers or []):
            out.append(conn)
    return out


def prefer(role: str, rec: Recommendation, installed: bool) -> Recommendation:
    """La raccomandazione con il modello predefinito del ruolo al primo posto, se installato."""
    best = next((m for m in load_catalog() if m.id == PREFERRED.get(role)), None) if installed else None
    if best is None:
        return rec
    return rec.model_copy(update={"best": best, "reason": f"{best.id}: installato sul PC, gratuito"})
