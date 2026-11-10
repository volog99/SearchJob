"""Schema della libreria dei connettori `catalog/connectors.yaml` (spec Selezione rapida §5.1)."""

import logging
import re
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from searchjob.catalog.files import load_yaml
from searchjob.catalog.registry import CatalogItem, Entry

log = logging.getLogger(__name__)
ConnectorKind = Literal["email", "ricerca_web", "fonte", "mcp_remoto", "mcp_locale", "personalizzato"]
GROUPS: dict[str, str] = {"email": "Email", "ricerca_web": "Ricerca web", "fonte": "Portali di lavoro",
                          "mcp_remoto": "Strumenti MCP", "mcp_locale": "Strumenti MCP", "personalizzato": "Altro"}
_SLOT = re.compile(r"\{(\w+)\}")


class ConnectorField(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^\w{1,40}$")
    etichetta: str
    tipo: Literal["testo", "email", "url", "numero", "segreto"] = "testo"
    facoltativo: bool = False
    cassaforte: str | None = None  # segreto comune a tutti (ricerca_web, fonti): lo salva solo l'admin; non va al frontend

    def public(self) -> dict[str, Any]:
        return self.model_dump(exclude={"cassaforte"})


class ConnectorTerms(BaseModel):
    vietano_automazione: bool = True
    avviso: str = Field(min_length=1)


class ConnectorSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nome: str
    tipo: ConnectorKind
    gruppo: str | None = None
    icona: str | None = None
    descrizione: str = ""
    campi: list[ConnectorField] = Field(default_factory=list)
    avvertenze: str | None = None
    termini: ConnectorTerms | None = None
    predefinito: Literal["spento", "acceso"] = "spento"
    aiuto: str | None = None
    url: str | None = None
    comando: list[str] | None = None
    adattatore: str | None = None
    domini: list[str] = Field(default_factory=list)
    smtp: dict[str, Any] | None = None
    smtp_alternativi: list[str] = Field(default_factory=list)
    imap: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _coherent(self) -> ConnectorSpec:
        if self.termini and self.predefinito != "spento":
            raise ValueError("Una voce contraria ai termini d'uso deve essere spenta")
        if self.tipo == "mcp_remoto" and not self.url:
            raise ValueError("Un connettore MCP remoto ha bisogno di `url`")
        if self.tipo == "mcp_locale" and not self.comando:
            raise ValueError("Un connettore MCP locale ha bisogno di `comando`")
        if self.tipo == "fonte" and not self.adattatore:
            raise ValueError("Una fonte ha bisogno di `adattatore`")
        ids = {f.id for f in self.campi}
        slots = set(_SLOT.findall(" ".join([self.url or "", *(self.comando or [])])))
        if slots - ids:
            raise ValueError(f"Segnaposto senza campo: {', '.join(sorted(slots - ids))}")
        return self

    def public(self) -> dict[str, Any]:
        """Dati per il frontend: nessun nome di segreto, nessun valore."""
        return {**self.model_dump(exclude={"campi"}, exclude_none=True), "campi": [f.public() for f in self.campi]}


def load_connectors() -> dict[str, ConnectorSpec]:
    """Voci valide del catalogo; quelle scritte male si saltano con un avviso nel registro."""
    out: dict[str, ConnectorSpec] = {}
    for key, raw in load_yaml("connectors.yaml").items():
        try:
            out[str(key)] = ConnectorSpec.model_validate(raw or {})
        except ValidationError as exc:
            log.warning("Connettore %s scritto male nel catalogo: %s", key, exc.errors()[0].get("msg"))
    return out


def get_connector(item_id: str) -> ConnectorSpec:
    """KeyError se la voce non c'è."""
    return load_connectors()[item_id]


def fill(template: list[str], values: dict[str, str]) -> list[str]:
    """Sostituisce i segnaposto {campo}; un segnaposto senza valore è un errore."""
    def one(part: str) -> str:
        def sub(m: re.Match[str]) -> str:
            value = str(values.get(m.group(1)) or "").strip()
            if not value:
                raise ValueError(f"Manca il campo «{m.group(1)}»")
            return value
        return _SLOT.sub(sub, part)
    return [one(p) for p in template]


def catalog_entries() -> Iterator[Entry]:
    """Voci della tendina «Aggiungi connettore»: gruppi per tipo, i comandi locali solo per l'amministratore."""
    items = sorted(load_connectors().items(), key=lambda kv: kv[1].tipo == "personalizzato")
    for key, spec in items:
        tags = (["Termini d'uso"] if spec.termini else []) + (["Gratis"] if spec.tipo == "ricerca_web"
                                                                and not spec.campi else [])
        item = CatalogItem(id=key, label=spec.nome, description=spec.descrizione, group=GROUPS[spec.tipo],
                           icon=spec.icona or "plug", tags=tags, data=spec.public())
        yield Entry(item, keywords=[key, *spec.domini], admin_only=spec.tipo == "mcp_locale")
