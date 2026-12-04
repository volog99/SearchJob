"""Elenco delle fonti dato dall'utente (`catalog/user_sites.yaml`, spec estrazione locale §3).

File a parte da `portals.yaml`: qui ci sono solo nome, indirizzo (o null), categoria e l'esito della classificazione,
un dato generico sui siti, non personale. Nessun sito si attiva da qui: lo decide l'utente nella pagina Fonti."""

from dataclasses import asdict, dataclass

from searchjob.catalog import files

FILE = "user_sites.yaml"
HEADER = ("# Fonti dell'elenco dell'utente (spec 2026-12-03-estrazione-locale-design.md §3; elenco ripulito in\n"
          "# 2026-12-03-estrazione-locale-elenco.md). `indirizzo: null` = non dato dall'utente: non si indovina.\n"
          "# `esito` (uno di `jobs.classify.Kind`, o null se il sito non si è letto) e `verificato_il` li scrive\n"
          "# scripts/classifica_fonti.py, con `motivo` (lo stesso del rapporto docs/fonti/) e, se l'esito viene dalla\n"
          "# sezione lavoro e non dalla home, `pagina`: «Attiva selezionati» parte da lì. `esito: adattatore` (con\n"
          "# `adattatore: <nome>`) = lo legge già un adattatore di jobs/sources/; `serve_js: true` = pagina vuota\n"
          "# senza JavaScript (spec 2026-12-04-js-formati-design.md §3).\n")


@dataclass(frozen=True)
class UserSite:
    id: str
    name: str
    address: str | None
    category: str
    outcome: str | None = None
    checked_on: str | None = None
    page: str | None = None  # sezione lavoro letta per l'esito, se diversa dalla home
    reason: str | None = None  # motivo dell'esito, lo stesso del rapporto
    adapter: str | None = None  # adattatore dedicato di `jobs/sources/` (`SourceKind`), con l'esito «adattatore»
    serve_js: bool = False  # la pagina statica è vuota: si riempie solo con JavaScript


_FIELDS = {"name": "nome", "address": "indirizzo", "category": "categoria", "outcome": "esito",
           "checked_on": "verificato_il", "page": "pagina", "reason": "motivo", "adapter": "adattatore", "serve_js": "serve_js"}
_OPTIONAL = {"page", "reason", "adapter", "serve_js"}  # facoltativi: nel file solo se ci sono


def user_sites() -> list[UserSite]:
    """I siti dell'elenco, nell'ordine del file. File mancante o vuoto → elenco vuoto."""
    out = []
    for sid, item in files.load_yaml(FILE).items():
        item = item or {}
        values = {field: (None if item.get(key) is None else str(item[key])) for field, key in _FIELDS.items()}
        out.append(UserSite(str(sid), values["name"] or "", values["address"], values["category"] or "",
                            values["outcome"], values["checked_on"], values["page"], values["reason"],
                            values["adapter"], item.get("serve_js") is True))
    return out


def save_user_sites(sites: list[UserSite]) -> None:
    """Riscrive l'elenco (con l'intestazione); le chiavi restano quelle italiane del file."""
    data = {s.id: {_FIELDS[k]: v for k, v in asdict(s).items()
                   if k != "id" and not (k in _OPTIONAL and v in (None, False))} for s in sites}
    files.save_yaml(FILE, data, HEADER)
