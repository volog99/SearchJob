"""Profilo dall'archivio LinkedIn o da un CV Europass, ed export Europass (spec C §2.4, tappa T13).

Due passi: `import` legge il file e risponde con l'anteprima (nulla si salva); `import/apply` salva solo le voci
scelte. Una credenziale digitale europea (EDC, JSON) non è un CV: l'anteprima la riconosce e la finestra, con la
conferma dell'utente, la carica nei Documenti con la loro rotta.
"""

import json
import uuid
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlmodel import Session

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.contacts.linkedin_import import (
    NetworkImportSummary,
    Scope,
    count_in_scope,
    import_connections,
)
from searchjob.core import sysinfo
from searchjob.documents import is_edc
from searchjob.profiles import Sheet, auto_accept, imports
from searchjob.profiles.imports.linkedin import BROKEN
from searchjob.profiles.imports.linkedin_connections import (
    NOT_CONNECTIONS,
    LinkedInConnection,
    missing_fields,
    read_connections,
)
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["profiles"])
MAX_IMPORT = 25 * 1024 * 1024
CHUNK = 1024 * 1024
SAMPLE = 20  # connessioni mostrate nell'anteprima
EDC_NOTE = "È una credenziale digitale europea: non va nel profilo ma si conserva nei Documenti"


class ConnectionsPreview(BaseModel):
    """Connessioni di LinkedIn trovate nel file: dati di terzi, si mostrano solo qui e non si salvano finché l'utente
    non sceglie «Aggiungi alla rubrica»."""
    total: int
    importable: int  # con l'URL del profilo, o con nome e azienda
    in_known_companies: int = 0  # di queste, quante lavorano in aziende dei tuoi annunci (ambito «known_companies»)
    with_email: int
    sample: list[LinkedInConnection]
    missing: list[str] = []  # colonne che l'export non ha (azienda, ruolo, email)


class ImportPreviewOut(BaseModel):
    format: Literal["linkedin", "europass", "edc"]  # «edc»: credenziale, da confermare nei Documenti
    items: list[imports.ImportPreviewItem] = []
    notes: list[str] = []
    connections: ConnectionsPreview | None = None


class ImportApplyIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    format: imports.Origin
    choices: list[imports.ImportChoice]


class ImportApplyOut(BaseModel):
    summary: imports.ImportSummary
    sheet: dict[str, Any]


def _edc(data: bytes) -> bool:
    try:
        raw = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return isinstance(raw, dict) and is_edc(raw)


@router.post("/profiles/{profile_id}/import", response_model=ImportPreviewOut)
def preview_import(profile_id: uuid.UUID, file: UploadFile, session: SessionDep,
                   user: CurrentUser) -> ImportPreviewOut:
    """Anteprima delle voci del file, ognuna con «nuovo», «doppione» o «conflitto»: non salva nulla."""
    # `def` (SE-4): la lettura del CV o dell'archivio gira nel pool di thread e non ferma il server
    profile = get_owned_profile(session, user, profile_id)
    filename, data = _upload(file)
    if filename.lower().endswith((".json", ".jsonld")) and _edc(data):
        # Spec §2.4: le credenziali si conservano nei Documenti. L'anteprima non salva: la finestra chiede conferma
        # e carica il file con la rotta dei Documenti, che lo legge e lo cifra come gli altri attestati.
        return ImportPreviewOut(format="edc", notes=[EDC_NOTE])
    notes: list[str] = []
    connections = _connections(session, profile.id, filename, data, notes)
    if filename.lower().endswith(".csv"):
        if connections is None:
            raise HTTPException(422, f"{filename}: {NOT_CONNECTIONS}"[:300])
        return ImportPreviewOut(format="linkedin", connections=connections)
    try:
        result = imports.read_import(filename, data)
    except imports.UnsupportedImport as exc:
        if connections is not None:  # archivio con le sole connessioni («Connessioni» nella richiesta a LinkedIn)
            return ImportPreviewOut(format="linkedin", connections=connections)
        raise HTTPException(422, f"{filename}: {exc}"[:300]) from None
    sheet = Sheet.model_validate(profile.sheet or {})
    return ImportPreviewOut(format=result.format, items=imports.preview(sheet, result.items),
                            notes=[*result.notes, *notes], connections=connections)


def _upload(file: UploadFile) -> tuple[str, bytes]:
    filename = file.filename or "file"
    data = bytearray()
    while chunk := file.file.read(CHUNK):  # a pezzi: un file enorme si ferma al tetto, non resta tutto in memoria
        data += chunk
        if len(data) > MAX_IMPORT:
            raise HTTPException(413, f"{filename}: file troppo grande per un CV o un archivio del profilo")
    return filename, bytes(data)


def _rows(filename: str, data: bytes, notes: list[str] | None = None) -> list[LinkedInConnection] | None:
    """Connessioni di un CSV o di uno ZIP; `None` se il file non le ha (un CV, un archivio senza Connections.csv).
    Con `notes`, un Connections.csv illeggibile dentro l'archivio del profilo diventa una nota e non ferma il resto."""
    if not filename.lower().endswith((".csv", ".zip")):
        return None
    try:
        return read_connections(data)
    except imports.UnsupportedImport as exc:
        if str(exc) in (NOT_CONNECTIONS, BROKEN):
            return None
        if notes is not None and filename.lower().endswith(".zip"):
            notes.append(str(exc))
            return None
        raise HTTPException(422, f"{filename}: {exc}"[:300]) from None


def _connections(session: Session, profile_id: uuid.UUID, filename: str, data: bytes,
                 notes: list[str]) -> ConnectionsPreview | None:
    rows = _rows(filename, data, notes)
    if rows is None:
        return None
    importable = [r for r in rows if r.url or (r.first_name or r.last_name) and r.company]
    return ConnectionsPreview(total=len(rows), importable=len(importable),
                              in_known_companies=count_in_scope(session, profile_id, rows),
                              with_email=sum(1 for r in rows if r.email), sample=importable[:SAMPLE],
                              missing=missing_fields(data, rows))


class ConnectionsApplyOut(BaseModel):
    summary: NetworkImportSummary


@router.post("/profiles/{profile_id}/import/connections", response_model=ConnectionsApplyOut)
def apply_connections(profile_id: uuid.UUID, file: UploadFile, session: SessionDep, user: CurrentUser,
                      scope: Annotated[Scope, Form()] = "all") -> ConnectionsApplyOut:
    """Scrive nella rubrica le connessioni del file, segnate «Rete LinkedIn» e nascoste dalla vista normale."""
    profile = get_owned_profile(session, user, profile_id)
    filename, data = _upload(file)
    rows = _rows(filename, data)
    if rows is None:
        raise HTTPException(422, f"{filename}: {NOT_CONNECTIONS}"[:300])
    return ConnectionsApplyOut(summary=import_connections(session, profile.id, rows, scope))


@router.post("/profiles/{profile_id}/import/apply", response_model=ImportApplyOut)
def apply_import(profile_id: uuid.UUID, body: ImportApplyIn, session: SessionDep,
                 user: CurrentUser) -> ImportApplyOut:
    """Salva le voci scelte; un dato già presente cambia solo se la voce ha `replace` (conferma dell'utente)."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        sheet, summary = imports.apply_choices(Sheet.model_validate(profile.sheet or {}), body.format, body.choices)
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:300]) from None
    profile.sheet = sheet.model_dump(mode="json", exclude_none=True)
    session.add(profile)
    session.commit()
    session.refresh(profile)
    if summary.added or summary.replaced:
        auto_accept.schedule_checks(profile.id)  # controllo del profilo e CV aggiornato, dopo il commit
    return ImportApplyOut(summary=summary, sheet=profile.sheet)


@router.get("/profiles/{profile_id}/europass.xml", response_class=Response)
def export_europass(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    """La scheda come CV Europass XML, da caricare nell'editor di europass.europa.eu («Importa CV»)."""
    profile = get_owned_profile(session, user, profile_id)
    xml = imports.to_europass_xml(Sheet.model_validate(profile.sheet or {}))
    name = f"CV Europass {profile.name}.xml"
    return Response(xml, media_type="application/xml",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


class AiAdviceOut(BaseModel):
    ram_gb: float | None  # None: memoria non leggibile
    way: Literal["chiave", "piccolo", "locale"]
    text: str


@router.get("/ai-advice", response_model=AiAdviceOut)
def ai_advice(_user: CurrentUser) -> AiAdviceOut:
    """Primo avvio (F41): quale via per l'AI, dalla memoria del PC. Nessun dato esce dal PC."""
    found = sysinfo.advice(sysinfo.total_ram_gb())
    return AiAdviceOut(ram_gb=found.ram_gb, way=found.way, text=found.text)
