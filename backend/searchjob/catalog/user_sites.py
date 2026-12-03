"""Elenco delle fonti dato dall'utente (`catalog/user_sites.yaml`, spec estrazione locale §3).

File a parte da `portals.yaml`: qui ci sono solo nome, indirizzo (o null), categoria e l'esito della classificazione,
un dato generico sui siti, non personale. Nessun sito si attiva da qui: lo decide l'utente nella pagina Fonti."""

from dataclasses import asdict, dataclass

import yaml

from searchjob.catalog import files

FILE = "user_sites.yaml"
HEADER = ("# Fonti dell'elenco dell'utente (spec 2026-12-03-estrazione-locale-design.md §3; elenco ripulito in\n"
          "# 2026-12-03-estrazione-locale-elenco.md). `indirizzo: null` = non dato dall'utente: non si indovina.\n"
          "# `esito` (uno di `jobs.classify.Kind`, o null se il sito non si è letto) e `verificato_il` li scrive\n"
          "# scripts/classifica_fonti.py; il motivo di ogni esito è nel rapporto docs/fonti/.\n")


@dataclass(frozen=True)
class UserSite:
    id: str
    name: str
    address: str | None
    category: str
    outcome: str | None = None
    checked_on: str | None = None


_FIELDS = {"name": "nome", "address": "indirizzo", "category": "categoria", "outcome": "esito",
           "checked_on": "verificato_il"}


def user_sites() -> list[UserSite]:
    """I siti dell'elenco, nell'ordine del file. File mancante o vuoto → elenco vuoto."""
    out = []
    for sid, item in files.load_yaml(FILE).items():
        item = item or {}
        values = {field: item.get(key) for field, key in _FIELDS.items()}
        out.append(UserSite(id=str(sid), **{k: (None if v is None else str(v)) for k, v in values.items()}))
    return out


def save_user_sites(sites: list[UserSite]) -> None:
    """Riscrive l'elenco (con l'intestazione); le chiavi restano quelle italiane del file."""
    data = {s.id: {_FIELDS[k]: v for k, v in asdict(s).items() if k != "id"} for s in sites}
    body = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120)
    (files.CATALOG_DIR / FILE).write_text(HEADER + body, encoding="utf-8")
