from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import col, select

from searchjob.ai import roles
from searchjob.ai.models import AiCall
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.profiles.models import Profile

router = APIRouter(prefix="/ai", tags=["ai"])
LIMIT = 100


class CloudCall(BaseModel):
    at: datetime
    destination: str
    what: str  # nome del ruolo, mai il testo inviato
    subject: str  # «testo» / «testo e immagine»
    pii_count: int  # dati sostituiti da segnaposto prima dell'invio
    ok: bool


@router.get("/cloud-log", response_model=list[CloudCall])
def cloud_log(session: SessionDep, user: CurrentUser) -> list[CloudCall]:
    """Gli invii al cloud dei profili dell'utente (F55): chi li ha ricevuti, cosa e quanti dati sostituiti."""
    mine = select(Profile.id).where(Profile.owner_id == user.id)
    rows = session.exec(select(AiCall).where(AiCall.cloud == True, col(AiCall.profile_id).in_(mine))  # noqa: E712
                        .order_by(col(AiCall.created_at).desc()).limit(LIMIT)).all()
    labels = {r.name: r.label for r in roles.ordered_roles()}
    return [CloudCall(at=r.created_at, destination=r.destination, what=labels.get(r.role, r.role), subject=r.subject,
                      pii_count=r.pii_count, ok=r.ok) for r in rows]
