"""Portali di lavoro dal catalogo (`catalog/portals.yaml`): elenco e riconoscimento dal dominio."""

from searchjob.catalog.files import load_yaml


def portal_ids() -> tuple[str, ...]:
    return tuple(load_yaml("portals.yaml"))


def portal_for_host(host: str | None) -> str | None:
    """Portale a cui appartiene il dominio (anche sottodomini, es. it.indeed.com → indeed)."""
    name = (host or "").lower().removeprefix("www.")
    if not name:
        return None
    for pid, item in load_yaml("portals.yaml").items():
        for domain in (item or {}).get("domini") or []:
            if name == domain or name.endswith("." + domain):
                return pid
    return None
