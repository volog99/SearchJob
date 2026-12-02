from fastapi import APIRouter, Depends
from pydantic.networks import EmailStr

from searchjob.api.deps import get_current_active_superuser
from searchjob.core import startup
from searchjob.core.startup import StartupStatus
from searchjob.models import Message
from searchjob.utils import generate_test_email, send_email

router = APIRouter(prefix="/utils", tags=["utils"])


@router.post(
    "/test-email/",
    dependencies=[Depends(get_current_active_superuser)],
    status_code=201,
)
def test_email(email_to: EmailStr) -> Message:
    """
    Test emails.
    """
    email_data = generate_test_email(email_to=email_to)
    send_email(
        email_to=email_to,
        subject=email_data.subject,
        html_content=email_data.html_content,
    )
    return Message(message="Email di prova inviata")


@router.get("/health-check/")
async def health_check() -> bool:
    return True


@router.get("/startup-status/")
def startup_status() -> StartupStatus:
    """Esito dell'ultimo avvio: `interface_stale` se la build dell'interfaccia è fallita (resta la precedente)."""
    return startup.startup_status()
