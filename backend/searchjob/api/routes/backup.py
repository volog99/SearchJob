from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel

from searchjob.api.deps import get_current_active_superuser
from searchjob.core.backup import BackupError, make_backup, restore_backup
from searchjob.core.files import FILES_DIR
from searchjob.core.vault import vault
from searchjob.models import Message

router = APIRouter(prefix="/backup", tags=["backup"], dependencies=[Depends(get_current_active_superuser)])
DATA_DIR = FILES_DIR.parent


class BackupIn(BaseModel):
    password: str


@router.post("")
def create_backup(body: BackupIn) -> Response:
    if not vault.is_unlocked:
        raise HTTPException(409, "Sblocca la cassaforte per creare il backup")
    current = vault.key()
    if not vault.unlock(body.password):
        vault._key = current  # noqa: SLF001  (la cassaforte resta sbloccata)
        raise HTTPException(400, "Master password errata")
    name = f"searchjob-backup-{date.today():%Y%m%d}.sjbak"
    return Response(make_backup(DATA_DIR, body.password), media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/restore", response_model=Message)
async def restore(file: UploadFile, password: str = Form(...)) -> Message:
    try:
        restore_backup(await file.read(), password, DATA_DIR)
    except BackupError as exc:
        raise HTTPException(400, str(exc))
    return Message(message="Backup ripristinato: riavvia SearchJob per completare")
