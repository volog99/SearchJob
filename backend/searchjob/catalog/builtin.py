"""Tipi di catalogo predefiniti (spec Selezione rapida §3): da dove arriva ogni elenco."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Any
from urllib.parse import urlparse

from searchjob.catalog.connectors import catalog_entries as connector_entries
from searchjob.catalog.email import email_presets
from searchjob.catalog.files import load_yaml
from searchjob.catalog.registry import CatalogItem, Entry, register


def _yaml_items(name: str, icon: str, *, keep: Any = None) -> Iterator[Entry]:
    for key, raw in load_yaml(name).items():
        v = raw or {}
        if keep and not keep(v):
            continue
        item = CatalogItem(id=str(key), label=v.get("nome") or str(key), description=v.get("descrizione") or "",
                           group=v.get("gruppo"), icon=v.get("icona") or icon, data=dict(v))
        yield Entry(item, keywords=[str(key), *(v.get("domini") or []), *(v.get("sinonimi") or [])])


def providers() -> Iterator[Entry]:
    for key, raw in load_yaml("providers.yaml").items():
        v, local = raw or {}, (raw or {}).get("tipo") == "locale"
        sub = v.get("tipo") == "abbonamento"  # uso personale dell'amministratore: gli altri non lo vedono
        tags = ["Gratis"] if local else ["Non disponibile" if v.get("disponibile") is False else "Solo per te"] if sub \
            else []
        item = CatalogItem(id=str(key), label=v.get("nome") or str(key), description=v.get("descrizione") or "",
                           group="Sul tuo PC" if local else "Abbonamento" if sub else "Cloud",
                           icon="monitor" if local else "cloud", tags=tags, data={**v, "tipo": v.get("tipo") or "api"})
        yield Entry(item, keywords=[str(key)], admin_only=sub)


def models() -> Iterator[Entry]:
    from searchjob.ai.catalog import load_catalog

    names = {k: (v or {}).get("nome") for k, v in load_yaml("providers.yaml").items()}
    for m in load_catalog():
        free = m.local or (m.price_in == 0 and m.price_out == 0)
        tags = [t for t, ok in (("Gratis", free), ("Immagini", m.vision), ("Ricerca web", m.web_search)) if ok]
        desc = "Sul tuo PC, gratis" if m.local else f"{m.price_in:g} € / {m.price_out:g} € per milione di token"
        yield Entry(CatalogItem(id=m.id, label=m.id, description=desc, group=names.get(m.provider) or m.provider, icon="cpu", tags=tags,
                                data=m.model_dump()))


@lru_cache(maxsize=1)
def _comuni() -> tuple[Entry, ...]:
    from searchjob.jobs.geo import comuni

    return tuple(Entry(CatalogItem(id=c.get("cc") or f"{c['n']}-{c.get('p')}", label=c["n"], group=c.get("p"),
                                   description=f"{c['n']} ({c.get('p')})", icon="map-pin",
                                   data={"provincia": c.get("p"), "lat": c.get("lat"), "lon": c.get("lon")}))
                 for c in comuni())


def comuni() -> tuple[Entry, ...]:
    return _comuni()


def roles() -> Iterator[Entry]:
    from searchjob.jobs.esco import occupations

    groups = load_yaml("isco_groups.yaml")
    for occ in occupations():
        alts = list(occ.labels[1:])
        desc = f"Anche: {', '.join(alts[:4])}" if alts else ""
        group = groups.get(occ.isco[:1]) if occ.isco else None
        yield Entry(CatalogItem(id=occ.uri or occ.labels[0], label=occ.labels[0], description=desc, group=group,
                                icon="briefcase", data={"isco": occ.isco}), keywords=alts)


def sectors() -> Iterator[Entry]:
    from searchjob.companies.sectors import all_sectors

    for s in all_sectors():
        yield Entry(CatalogItem(id=s.key, label=s.nome, icon="factory"), keywords=[s.key])


def agencies() -> Iterator[Entry]:
    from searchjob.jobs.sources.agency_jsonld import agencies as load

    for key, v in load().items():
        site = urlparse((v or {}).get("sitemap") or "").netloc.removeprefix("www.")
        yield Entry(CatalogItem(id=key, label=(v or {}).get("nome") or key, description=site, icon="building",
                                data={"sito": site}), keywords=[key])


KEY_GROUPS = {"annunci": "Annunci e ricerca web", "aziende": "Aziende e reputazione"}


def key_services() -> Iterator[Entry]:
    """Servizi con chiave API (spec Selezione rapida §6.1): provider AI e servizi di `keys.yaml`."""
    for entry in providers():
        entry.item.group = "Provider AI"
        yield entry
    for key, raw in load_yaml("keys.yaml").items():
        v = raw or {}
        item = CatalogItem(id=str(key), label=v.get("nome") or str(key), description=v.get("descrizione") or "",
                           group=KEY_GROUPS.get(v.get("gruppo") or "annunci", "Annunci e ricerca web"), icon="key",
                           data={**v, "tipo": "servizio"})
        yield Entry(item, keywords=[str(key)])


def api_sources() -> Iterator[Entry]:
    from searchjob.jobs.limits import api_catalog

    for key, v in api_catalog().items():
        host = urlparse((v or {}).get("url") or "").netloc
        yield Entry(CatalogItem(id=key, label=key.capitalize(), description=host, icon="plug"))


def register_builtin() -> None:
    register("provider", providers)
    register("modelli", models)
    register("comuni", comuni, system_search="locale")
    register("ruoli", roles, system_search="locale")
    register("settori", sectors)
    register("agenzie", agencies, system_search="web")
    register("portali", lambda: _yaml_items("portals.yaml", "globe"), system_search="web")
    register("preset_email", lambda: (e for e in _yaml_items("connectors.yaml", "mail") if e.item.id in email_presets()))
    register("connettori", connector_entries, system_search="web")
    register("plugin", lambda: _yaml_items("plugins.yaml", "puzzle"), system_search="web")
    register("fonti_api", api_sources, system_search="fonti")
    register("servizi_chiave", key_services)
    register("lingue", lambda: _yaml_items("lingue.yaml", "languages"))  # lavori rimandati R3
    register("patenti", lambda: _yaml_items("patenti.yaml", "car"))
