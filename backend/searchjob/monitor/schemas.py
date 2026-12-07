"""Eventi del monitor: schemi chiusi (`extra="forbid"`), solo numeri, elenchi chiusi e identificatori nostri.

Eccezioni dichiarate alla regola «niente testo libero»: il nome della fonte (`SourceName`) e del modello AI
(`ModelName`), ripuliti dallo schema stesso (`monitor/clean.py`). Un tipo di evento nuovo è uno schema in più qui e
nell'unione `Event`; `tests/monitor/test_schemas.py` controlla che non entri un campo testo non dichiarato.
"""

import re
from datetime import datetime
from typing import Annotated, Literal, get_args

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from searchjob.monitor.clean import ModelName, SourceName

Phase = Literal["inizio", "fine", "info"]
ErrorCategory = Literal["rete", "chiave", "limite", "non_disponibile", "risposta_non_valida", "troncata", "interno"]
Outcome = Literal["in_corso", "ok", "errore"]

# Identificatori nostri: ruoli, provider, tipi di fonte, lavori e pianificazioni (minuscole, cifre, `_ . -`).
Ident = Annotated[str, Field(pattern=r"^[a-z0-9_.\-]{0,80}$")]
ClassName = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")]
# Modello di una rotta (`/api/v1/profiles/{profile_id}`), mai il percorso con i valori; «sconosciuta» se manca.
# Ogni tratto è un segnaposto `{nome}` o una parola minuscola con al massimo due cifre (`v1`), con un'estensione
# facoltativa (`europass.xml`): numeri, UUID, codici, nomi con maiuscole o spazi, email e query non passano. Limite: un valore tutto minuscolo (`/contatti/mario`) sembrerebbe
# una parola, per questo M3 passa solo il modello della rotta (`path_format`), mai `scope["path"]`.
_SEGMENT = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]{0,40}(?::[a-z]{1,10})?\}|[a-z][a-z0-9_\-]{0,40}(?:\.[a-z]{2,4})?")


def _route_template(value: str) -> str:
    if value == "sconosciuta":
        return value
    parts = value.removesuffix("/").split("/") if len(value) <= 300 else []
    if len(parts) < 2 or parts[0] != "" or not all(
            _SEGMENT.fullmatch(p) and (p.startswith("{") or sum(c.isdigit() for c in p) <= 2) for p in parts[1:]):
        raise ValueError("non è il modello di una rotta")
    return value


RouteTemplate = Annotated[str, AfterValidator(_route_template)]
RowId = Annotated[str, Field(pattern=r"^[a-z0-9]{1,40}$")]
MonitorEntryId = Annotated[str, Field(pattern=r"^[a-z0-9]{1,40}:[0-9]{1,18}$")]
Seconds = Annotated[float, Field(ge=0)] | None
Count = Annotated[int, Field(ge=0)] | None

# Tipi di `documents/data/tipi.yaml`, etichette di `documents/identity.py` e tre fisse (spec, «Documenti: solo il
# tipo»). Il test di contratto le confronta con i due file; un valore fuori elenco diventa «Documento».
DocumentType = Literal[
    "Curriculum vitae", "Cedolino paga", "Certificazione Unica", "Estratto conto contributivo INPS",
    "Scheda anagrafica professionale (SAP)", "Dichiarazione di immediata disponibilità (DID)", "Patto di servizio",
    "Contratto di lavoro (UNILAV)", "Lettera d'offerta / proposta di assunzione", "Attestato sicurezza sul lavoro",
    "Attestato HACCP",
    "Attestato carrelli elevatori", "Diploma o titolo di studio", "Verbale di invalidità / L. 68/99",
    "Certificato medico o di malattia", "Idoneità alla mansione", "Referto o cartella clinica", "Prescrizione medica",
    "Esenzione ticket", "Certificato di gravidanza", "Certificato di infortunio INAIL", "Certificato vaccinale",
    "Carta d'identità", "Passaporto", "Patente", "Permesso di soggiorno", "Tessera sanitaria", "Codice fiscale",
    "Documento d'identità", "CV", "Documento",
]
DOCUMENT_TYPES = frozenset(get_args(DocumentType))


def document_type_of(value: object) -> str:
    """Tipo di documento per il monitor: un valore fuori dall'elenco chiuso (anche il testo libero dell'Analista)
    diventa «Documento»."""
    return value if isinstance(value, str) and value in DOCUMENT_TYPES else "Documento"


class _Closed(BaseModel):
    # immutabili e rivalidati quando entrano in una voce: un evento fatto con `model_construct` o cambiato dopo
    # non scavalca pattern e pulizia dei nomi
    model_config = ConfigDict(extra="forbid", frozen=True, revalidate_instances="always")


class Failure(_Closed):
    category: ErrorCategory
    error_class: ClassName


class ActivityEvent(_Closed):
    """Un lavoro in background o una pianificazione: il gruppo dentro cui stanno gli altri eventi."""
    type: Literal["attivita"] = "attivita"
    kind: Literal["lavoro", "pianificazione"]
    name: Ident  # tipo del lavoro (`documents.analyze`) o nome della pianificazione
    status: Literal["in_corso", "fatto", "errore", "riprova"] = "in_corso"
    progress: Annotated[int, Field(ge=0, le=100)] | None = None
    attempt: Count = None
    seconds: Seconds = None
    failure: Failure | None = None


class AiEvent(_Closed):
    type: Literal["ai"] = "ai"
    role: Ident
    provider: Ident
    model: ModelName = ""
    local: bool
    attempt: Annotated[int, Field(ge=0)] = 1
    reserve: bool = False
    seconds: Seconds = None
    input_tokens: Count = None
    output_tokens: Count = None
    cache_tokens: Count = None
    outcome: Outcome = "in_corso"
    failure: Failure | None = None


class AiSkipEvent(_Closed):
    type: Literal["ai_salto"] = "ai_salto"
    role: Ident
    model: ModelName | None = None
    reason: Literal["budget", "privacy", "conferma", "immagini", "non_avviabile"]


class AiNotRunEvent(_Closed):
    """Il ruolo non ha usato nessun modello: catena vuota, solo modelli in cloud dove serve il PC, o tutti saltati
    prima di una chiamata. Senza questa riga l'errore resta invisibile (prova reale del 05/12/2026)."""
    type: Literal["ai_non_usata"] = "ai_non_usata"
    role: Ident
    reason: Literal["nessun_modello", "chiave_mancante", "serve_pc", "tutti_saltati"]


class CheckEvent(_Closed):
    """Verifica di un collegamento AI dalle impostazioni."""
    type: Literal["verifica"] = "verifica"
    provider: Ident
    outcome: Outcome = "in_corso"
    seconds: Seconds = None
    failure: Failure | None = None


class SourceEvent(_Closed):
    type: Literal["fonte"] = "fonte"
    kind: Ident
    name: SourceName = ""
    jobs: Count = None
    outcome: Literal["in_corso", "ok", "rimandata", "da_configurare", "da_aggiornare", "errore"] = "in_corso"
    seconds: Seconds = None
    failure: Failure | None = None


class DocumentEvent(_Closed):
    type: Literal["documento"] = "documento"
    document_type: Annotated[DocumentType, BeforeValidator(document_type_of)] = "Documento"


class ServerErrorEvent(_Closed):
    type: Literal["errore_server"] = "errore_server"
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "ALTRO"]
    route: RouteTemplate = "sconosciuta"
    failure: Failure | None = None


class DiscoveryEvent(_Closed):
    """Scoperta di fonti: siti trovati, sito aggiunto a mano, ricetta reimparata, attivazione."""
    type: Literal["scoperta"] = "scoperta"
    operation: Literal["siti", "a_mano", "reimpara", "attiva"]
    name: SourceName | None = None
    found: Count = None
    outcome: Outcome = "in_corso"
    seconds: Seconds = None
    failure: Failure | None = None


class CompaniesEvent(_Closed):
    type: Literal["aziende"] = "aziende"
    found: Count = None
    outcome: Literal["in_corso", "ok", "parziale", "errore"] = "in_corso"
    seconds: Seconds = None
    failure: Failure | None = None


class LinksEvent(_Closed):
    type: Literal["link"] = "link"
    checked: Annotated[int, Field(ge=0)]
    dead: Annotated[int, Field(ge=0)]


class ImportEvent(_Closed):
    type: Literal["import"] = "import"
    origin: Literal["link", "testo"]
    outcome: Outcome = "in_corso"
    seconds: Seconds = None
    failure: Failure | None = None


class FallbackEvent(_Closed):
    """Ripiego AI sulla pagina di una fonte."""
    type: Literal["ripiego"] = "ripiego"
    name: SourceName = ""
    jobs: Count = None
    outcome: Literal["in_corso", "ok", "rimandata", "errore"] = "in_corso"
    seconds: Seconds = None
    failure: Failure | None = None


class AffinityEvent(_Closed):
    type: Literal["affinita"] = "affinita"
    jobs: Annotated[int, Field(ge=0)]
    seconds: Seconds = None


Event = Annotated[
    ActivityEvent | AiEvent | AiSkipEvent | AiNotRunEvent | CheckEvent | SourceEvent | DocumentEvent | ServerErrorEvent
    | DiscoveryEvent | CompaniesEvent | LinksEvent | ImportEvent | FallbackEvent | AffinityEvent,
    Field(discriminator="type"),
]


class MonitorEntry(_Closed):
    """Una voce del flusso: `row_id` lega inizio e fine della stessa operazione, `activity_id` il gruppo."""
    id: MonitorEntryId  # "avvio:numero", anche l'id dell'evento SSE
    at: datetime
    activity_id: RowId | None = None
    row_id: RowId
    phase: Phase
    event: Event
