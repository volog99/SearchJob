"""Provider AI dal catalogo (`catalog/providers.yaml`): indirizzo predefinito e provider sul PC."""

from searchjob.catalog.files import load_yaml


def default_url(provider: str) -> str | None:
    """Indirizzo compatibile OpenAI del provider (None se non c'è o il provider è sconosciuto)."""
    item = load_yaml("providers.yaml").get(provider) or {}
    return item.get("url") or None


def local_ids() -> set[str]:
    """Provider che girano sul PC dell'utente (nessun dato esce)."""
    return {k for k, v in load_yaml("providers.yaml").items() if (v or {}).get("tipo") == "locale"}
