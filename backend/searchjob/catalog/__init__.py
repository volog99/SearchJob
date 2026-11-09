"""Libreria di selezione rapida: un registro di cataloghi con la stessa ricerca (spec Selezione rapida §3)."""

from searchjob.catalog.registry import (
    CatalogItem,
    CatalogPage,
    Entry,
    query,
    register,
    system_search_mode,
    types,
)

__all__ = ["CatalogItem", "CatalogPage", "Entry", "query", "register", "system_search_mode", "types"]
