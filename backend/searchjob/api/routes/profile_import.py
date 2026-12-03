"""Profilo dall'archivio LinkedIn o da un CV Europass, ed export Europass (spec C §2.4, tappa T13).

Due passi: `import` legge il file e risponde con l'anteprima (nulla si salva); `import/apply` salva solo le voci
scelte. Una credenziale digitale europea (EDC, JSON) non è un CV: va nei Documenti come gli altri attestati.
"""

import json
import uuid
from typing import Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked
from searchjob.documents.ingest import ingest_upload
from searchjob.documents.readers.credentials import is_edc
from searchjob.profiles import Sheet, auto_accept, imports
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["profiles"])
MAX_IMPORT = 25 * 1024 * 1024


class ImportPreviewOut(BaseModel):
    format: Literal["linkedin", "europass", "edc"]
    items: list[imports.ImportPreviewItem] = []
    notes: list[str] = []
    document_id: uuid.UUID | None = None  # solo per la credenziale EDC salvata nei Documenti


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
async def preview_import(profile_id: uuid.UUID, file: UploadFile, session: SessionDep,
                         user: CurrentUser) -> ImportPreviewOut:
    """Anteprima delle voci del file, ognuna con «nuovo», «doppione» o «conflitto»: non salva nulla."""
    profile = get_owned_profile(session, user, profile_id)
    data = await file.read()
    filename = file.filename or "file"
    if len(data) > MAX_IMPORT:
        raise HTTPException(413, f"{filename}: file troppo grande (max 25 MB)")
    if filename.lower().endswith((".json", ".jsonld")) and _edc(data):
        try:
            document = ingest_upload(session, profile, filename, data)
        except VaultLocked:
            raise HTTPException(409, "Sblocca la cassaforte per salvare la credenziale") from None
        return ImportPreviewOut(format="edc", document_id=document.id,
                                notes=["Credenziale digitale europea salvata nei Documenti"])
    try:
        result = imports.read_import(filename, data)
    except imports.UnsupportedImport as exc:
        raise HTTPException(422, f"{filename}: {exc}"[:300]) from None
    sheet = Sheet.model_validate(profile.sheet or {})
    return ImportPreviewOut(format=result.format, items=imports.preview(sheet, result.items), notes=result.notes)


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
