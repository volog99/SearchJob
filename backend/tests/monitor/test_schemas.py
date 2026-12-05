"""Contratto degli eventi del monitor: niente testo libero, salvo nome della fonte e del modello ripuliti (spec,
«Dati personali: esclusi per costruzione»)."""

import types
import typing
from pathlib import Path
from typing import Annotated, Any, Literal, get_args, get_origin

import pytest
import yaml
from pydantic import BaseModel, TypeAdapter, ValidationError

from searchjob.documents.identity import _KEYWORDS
from searchjob.monitor import clean, schemas
from searchjob.monitor.clean import clean_model, clean_name

EVENTS: list[type[BaseModel]] = list(get_args(get_args(schemas.Event)[0]))
# Ogni campo testo ammesso: identificatore con pattern, nome di fonte o di modello ripulito. Un campo nuovo `str`
# fa fallire il test finché non lo si dichiara qui (e lo si protegge).
DECLARED_STR = {
    ("Failure", "error_class"): "ident",
    ("ActivityEvent", "name"): "ident",
    ("AiEvent", "role"): "ident", ("AiEvent", "provider"): "ident", ("AiEvent", "model"): "model",
    ("AiSkipEvent", "role"): "ident", ("AiSkipEvent", "model"): "model",
    ("AiNotRunEvent", "role"): "ident",
    ("CheckEvent", "provider"): "ident",
    ("SourceEvent", "kind"): "ident", ("SourceEvent", "name"): "name",
    ("ServerErrorEvent", "route"): "ident",
    ("DiscoveryEvent", "name"): "name",
    ("FallbackEvent", "name"): "name",
    ("MonitorEntry", "id"): "ident", ("MonitorEntry", "activity_id"): "ident", ("MonitorEntry", "row_id"): "ident",
}
SPY = "Mario Rossi mario.rossi@example.com"


def _models() -> list[type[BaseModel]]:
    return [*EVENTS, schemas.Failure, schemas.MonitorEntry]


def _is_free_str(annotation: Any) -> bool:
    """Vero se nel tipo c'è un `str` (anche dentro `Annotated` o un'unione); i `Literal` sono elenchi chiusi."""
    if annotation is str:
        return True
    origin = get_origin(annotation)
    if origin is Literal:
        return False
    if origin is Annotated:
        return _is_free_str(get_args(annotation)[0])
    if origin in (typing.Union, types.UnionType):
        return any(_is_free_str(a) for a in get_args(annotation))
    return False


def test_every_event_is_in_the_union_with_its_type() -> None:
    types_ = [m.model_fields["type"].default for m in EVENTS]
    assert len(types_) == len(set(types_)) == 14
    assert "attivita" in types_ and "ai" in types_ and "errore_server" in types_


@pytest.mark.parametrize("model", _models(), ids=lambda m: m.__name__)
def test_extra_fields_are_forbidden(model: type[BaseModel]) -> None:
    assert model.model_config.get("extra") == "forbid"


@pytest.mark.parametrize("model", EVENTS, ids=lambda m: m.__name__)
def test_unknown_field_is_refused_through_the_union(model: type[BaseModel]) -> None:
    data = _minimal(model) | {"payload": SPY}
    with pytest.raises(ValidationError):
        TypeAdapter(schemas.Event).validate_python(data)


def test_no_text_field_outside_the_declared_list() -> None:
    found = {(m.__name__, name) for m in _models() for name, f in m.model_fields.items() if _is_free_str(f.annotation)}
    assert found == set(DECLARED_STR)


@pytest.mark.parametrize(("model_name", "field"), [k for k, v in DECLARED_STR.items() if v == "ident"])
def test_identifier_fields_refuse_free_text(model_name: str, field: str) -> None:
    model = next(m for m in _models() if m.__name__ == model_name)
    for bad in (SPY, "a/b?q=1", "https://x.it", "riga\nnuova"):
        with pytest.raises(ValidationError):
            model.model_validate(_minimal(model) | {field: bad})


@pytest.mark.parametrize("model", EVENTS, ids=lambda m: m.__name__)
def test_every_event_works_with_empty_optional_fields(model: type[BaseModel]) -> None:
    """Campi vuoti (nome, modello, token, tipo di documento assenti): l'evento si crea e si serializza."""
    event = model.model_validate(_minimal(model))
    entry = schemas.MonitorEntry(id="a1:1", at="2026-12-05T10:00:00Z", activity_id=None, row_id="r1", phase="info",
                          event=event)
    assert schemas.MonitorEntry.model_validate_json(entry.model_dump_json()) == entry


def test_document_type_is_the_closed_list_of_the_documents_module() -> None:
    tipi = yaml.safe_load((Path(clean.__file__).parents[1] / "documents/data/tipi.yaml").read_text(encoding="utf-8"))
    expected = {t["tipo"] for t in tipi["tipi"]} | {label for _, label in _KEYWORDS}
    expected |= {"Documento d'identità", "CV", "Documento"}
    assert set(get_args(schemas.DocumentType)) == expected


def test_unknown_document_type_becomes_documento() -> None:
    assert schemas.DocumentEvent(document_type="Carta d'identità").document_type == "Carta d'identità"
    free = schemas.DocumentEvent.model_validate({"document_type": "Lettera di Mario Rossi al dottor Bianchi"})
    assert free.document_type == "Documento"
    assert schemas.DocumentEvent.model_validate({"document_type": None}).document_type == "Documento"


def test_source_and_model_names_are_cleaned_by_the_schema() -> None:
    src = schemas.SourceEvent(kind="jsonld", name="https://www.indeed.it/lavoro?q=mario&loc=Pavia")
    assert src.name == "www.indeed.it"
    ai = schemas.AiEvent(role="estrattore", provider="ollama", model="mario@example.com qwen3", local=True)
    assert ai.model == "qwen3"


@pytest.mark.parametrize("path", [
    "/api/v1/profiles/3f2a9c1e-7b4d-4e8a-9c3f-1a2b3c4d5e6f", "/api/v1/profiles/a3f9cdeb-ab4d-4e8a-9c3f-1a2b3c4d5e6f",
    "/api/v1/jobs/123", "/api/v1/documents/CV_Mario.pdf", "/api/v1/documents/cv mario.pdf", "/api/v1/contacts/Mario", "/api/v1/x?q=1",
    "/api/v1/mail/mario@example.com", "/api/v1/codici/rssmra80a01h501u",
])
def test_route_template_refuses_paths_with_values(path: str) -> None:
    with pytest.raises(ValidationError):
        schemas.ServerErrorEvent(method="GET", route=path)


def test_route_template_accepts_models_and_unknown() -> None:
    for path in ("/api/v1/profiles/{profile_id}/jobs", "/api/v1/files/{path:path}", "sconosciuta"):
        assert schemas.ServerErrorEvent(method="GET", route=path).route == path


def test_every_real_route_model_is_accepted() -> None:
    """Ogni modello di rotta vera dell'app (percorso completo, come nell'OpenAPI) deve reggere lo schema. Con FastAPI
    0.162 i router inclusi non compaiono in `app.routes` (`_IncludedRouter`): M3 verifica che cosa c'è in
    `scope["route"]` e prova una rotta inesistente («sconosciuta»)."""
    from searchjob.main import app

    paths = set(app.openapi()["paths"])
    refused = []
    for path in paths:
        try:
            schemas.ServerErrorEvent(method="GET", route=path)
        except ValidationError:
            refused.append(path)
    assert len(paths) > 100 and refused == []


# --- pulizia dei nomi -----------------------------------------------------------------------------------------

def test_clean_name_reduces_an_address_without_scheme_to_the_host() -> None:
    assert clean_name("indeed.it/lavoro?q=Mario&loc=Pavia") == "indeed.it"
    assert clean_name("sito.example.it?nome=Mario") == "sito.example.it"
    assert clean_name("Offerte adecco.it/annunci/mario-rossi") == "Offerte adecco.it"
    assert clean_name("lavoro.example.it#candidato=Mario") == "lavoro.example.it"


def test_clean_name_false_positives_stay() -> None:
    """Un nome senza indirizzo non si tocca (falso positivo del riconoscitore)."""
    assert clean_name("Indeed Italia") == "Indeed Italia"
    assert clean_name("Lavoro 3.0 / Annunci") == "Lavoro 3.0 / Annunci"
    assert clean_name("Indeed.it") == "Indeed.it"

def test_clean_name_keeps_the_host_of_an_address() -> None:
    assert clean_name("https://user:pw@lavoro.example.it/cerca?nome=Mario&tel=3331234567") == "lavoro.example.it"
    assert clean_name("Offerte www.adecco.it/annunci?id=12345678") == "Offerte www.adecco.it"


def test_clean_name_removes_email_and_long_numbers() -> None:
    assert clean_name("Indeed mario.rossi@example.com") == "Indeed"
    assert clean_name("Agenzia +39 333 123 4567 Pavia") == "Agenzia Pavia"
    assert clean_name("Tel 333.123.45.67") == "Tel"
    assert clean_name("Annunci 2026") == "Annunci 2026"  # anni e numeri brevi restano


def test_clean_name_joins_spaces_and_cuts_long_names() -> None:
    assert clean_name("  Indeed \n\t Italia  ") == "Indeed Italia"
    assert len(clean_name("Sito " * 40)) <= 60


def test_clean_name_empty_and_nothing_left() -> None:
    assert clean_name("") == ""
    assert clean_name("mario@example.com 3331234567") == ""


def test_clean_model_keeps_versions() -> None:
    assert clean_model("claude-x-20250929") == "claude-x-20250929"
    assert clean_model("qwen3-vl:8b") == "qwen3-vl:8b"
    assert clean_model("http://localhost:11434/v1?key=SEGRETA") == "localhost"
    assert clean_model("modello mario@example.com") == "modello"
    assert len(clean_model("m" * 200)) == 80
    assert clean_model("") == ""


def _searchjob_imports(folder: Path) -> set[str]:
    import ast

    found: set[str] = set()
    for path in folder.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("searchjob"):
                found |= {f"{node.module}.{a.name}" if node.module == "searchjob" else node.module for a in node.names}
            elif isinstance(node, ast.Import):
                found |= {a.name for a in node.names if a.name.startswith("searchjob")}
    return found


def test_monitor_imports_only_core_and_core_never_imports_monitor() -> None:
    root = Path(clean.__file__).parents[1]
    outside = {m for m in _searchjob_imports(root / "monitor")
               if not m.startswith(("searchjob.monitor", "searchjob.core"))}
    assert outside == set()
    assert {m for m in _searchjob_imports(root / "core") if m.startswith("searchjob.monitor")} == set()


def _minimal(model: type[BaseModel]) -> dict[str, Any]:
    """Il minimo di campi obbligatori di ogni evento (tutti gli altri restano vuoti)."""
    required: dict[str, dict[str, Any]] = {
        "ActivityEvent": {"kind": "lavoro", "name": "application.form"},
        "AiEvent": {"role": "estrattore", "provider": "ollama", "local": True},
        "AiSkipEvent": {"role": "estrattore", "reason": "budget"},
        "AiNotRunEvent": {"role": "valutatore_lotto", "reason": "nessun_modello"},
        "CheckEvent": {"provider": "openai"},
        "SourceEvent": {"kind": "jsonld"},
        "DocumentEvent": {},
        "ServerErrorEvent": {"method": "GET", "route": "/api/v1/profiles/{profile_id}"},
        "DiscoveryEvent": {"operation": "siti"},
        "CompaniesEvent": {},
        "LinksEvent": {"checked": 0, "dead": 0},
        "ImportEvent": {"origin": "link"},
        "FallbackEvent": {},
        "AffinityEvent": {"jobs": 0},
        "Failure": {"category": "interno", "error_class": "ValueError"},
        "MonitorEntry": {"id": "a1:1", "at": "2026-12-05T10:00:00Z", "row_id": "r1", "phase": "info",
                  "event": {"type": "affinita", "jobs": 1}},
    }
    return {"type": model.model_fields["type"].default} | required[model.__name__] if "type" in model.model_fields \
        else required[model.__name__]
