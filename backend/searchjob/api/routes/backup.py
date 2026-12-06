
from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel

from searchjob.api.deps import get_current_active_superuser
from searchjob.core import clock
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
    # password scelta per questo backup (non c'è più la master password): il file porta anche la chiave
    name = f"searchjob-backup-{clock.today_rome():%Y%m%d}.sjbak"
    return Response(make_backup(DATA_DIR, body.password, vault_key=vault.key(),
                                keys_key=vault.tier_key()), media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/restore", response_model=Message)
def restore(file: UploadFile, password: str = Form(...)) -> Message:
    # `def` (SE-4): decifrare e scompattare il backup gira nel pool di thread e non ferma il server
    try:
        restore_backup(file.file.read(), password, DATA_DIR)
    except BackupError as exc:
        raise HTTPException(400, str(exc))
    return Message(message="Backup ripristinato: riavvia SearchJob per completare")
