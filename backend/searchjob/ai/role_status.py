"""Avvisi non bloccanti sul modello scelto per un ruolo (spec Selezione rapida §7.2)."""

from searchjob.ai.catalog import ModelInfo
from searchjob.ai.recommend import RoleRequirements

COST_RATIO = 3


def _price(m: ModelInfo) -> float:
    return m.price_in + m.price_out


def role_warnings(req: RoleRequirements, chosen: ModelInfo | None, model_id: str | None,
                  recommended: ModelInfo | None) -> list[str]:
    """`chosen` è la voce di catalogo del modello scelto (None se fuori catalogo); `model_id` ciò che si è scelto."""
    if not model_id:
        return []
    if chosen is None:
        return ["Caratteristiche non note: non posso controllare se va bene"]
    out = []
    if req.vision and not chosen.vision:
        out.append("Questo modello non legge immagini: i documenti scansionati non verranno letti")
    if req.tool_use and not chosen.tool_use:
        out.append("Questo modello non usa strumenti: il ruolo non potrà fare azioni")
    if req.web_search and not chosen.web_search:
        out.append("Questo modello non cerca sul web: il ruolo non troverà informazioni aggiornate")
    if chosen.context < req.min_context:
        out.append("Questo modello non legge testi lunghi come quelli di questo ruolo: potrebbe tagliarli")
    if recommended and recommended.id != chosen.id and _price(chosen) > 0:
        if _price(recommended) == 0:
            out.append("Costa di più del consigliato, che è gratuito")
        elif (ratio := _price(chosen) / _price(recommended)) > COST_RATIO:
            out.append(f"Costa circa {round(ratio)} volte il consigliato")
    return out
