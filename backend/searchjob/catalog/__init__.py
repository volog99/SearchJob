"""Libreria di selezione rapida: un registro di cataloghi con la stessa ricerca (spec Selezione rapida §3)."""

from searchjob.catalog.files import load_yaml
from searchjob.catalog.registry import (
    CatalogItem,
    CatalogPage,
    Entry,
    query,
    register,
    system_search_mode,
    types,
)
from searchjob.catalog.user_sites import UserSite, save_user_sites, user_sites

__all__ = ["CatalogItem", "CatalogPage", "Entry", "UserSite", "load_yaml", "query", "register", "save_user_sites",
           "system_search_mode", "types", "user_sites"]
