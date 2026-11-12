from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm

from searchjob import crud
from searchjob.api.deps import (
    CurrentUser,
    MultiUserOnly,
    SessionDep,
    get_current_active_superuser,
)
from searchjob.core import security
from searchjob.core.config import settings
from searchjob.models import Message, NewPassword, Token, UserPublic, UserUpdate
from searchjob.utils import (
    generate_password_reset_token,
    generate_reset_password_email,
    send_email,
    verify_password_reset_token,
)

router = APIRouter(tags=["login"])


@router.post("/login/access-token")
def login_access_token(
    session: SessionDep, form_data: Annotated[OAuth2PasswordRequestForm, Depends()]
) -> Token:
    """
    OAuth2 compatible token login, get an access token for future requests
    """
    user = crud.authenticate(
        session=session, email=form_data.username, password=form_data.password
    )
    if not user:
        raise HTTPException(status_code=400, detail="Email o password errati")
    elif not user.is_active:
        raise HTTPException(status_code=400, detail="Utente non attivo")
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return Token(
        access_token=security.create_access_token(
            user.id, expires_delta=access_token_expires, hashed_password=user.hashed_password
        )
    )


@router.post("/login/auto", response_model=Token)
def login_auto(session: SessionDep) -> Token:
    """Utente unico (spec 2026-11-12): il token arriva senza password. Con «più utenti» acceso non esiste."""
    from sqlmodel import select

    from searchjob.models import User
    from searchjob.settings.service import get_settings

    if get_settings(session).multi_user:
        raise HTTPException(404, "Accesso con password attivo")
    user = session.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).first()
    if user is None or not user.is_active:
        raise HTTPException(503, "Utente principale mancante: riavvia SearchJob")
    return Token(access_token=security.create_access_token(
        user.id, expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        hashed_password=user.hashed_password))


@router.post("/login/test-token", response_model=UserPublic)
def test_token(current_user: CurrentUser) -> Any:
    """
    Test access token
    """
    return current_user


@router.post("/password-recovery/{email}", dependencies=[MultiUserOnly])
def recover_password(email: str, session: SessionDep) -> Message:
    """
    Password Recovery
    """
    user = crud.get_user_by_email(session=session, email=email)

    # Always return the same response to prevent email enumeration attacks
    # Only send email if user actually exists
    if user and settings.emails_enabled:  # senza posta configurata la risposta resta uguale per tutti (niente 500)
        password_reset_token = generate_password_reset_token(email=email)
        email_data = generate_reset_password_email(
            email_to=user.email, email=email, token=password_reset_token
        )
        send_email(
            email_to=user.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return Message(
        message="Se l'email è registrata, ti abbiamo inviato un link per recuperare la password"
    )


@router.post("/reset-password/", dependencies=[MultiUserOnly])
def reset_password(session: SessionDep, body: NewPassword) -> Message:
    """
    Reset password
    """
    email = verify_password_reset_token(token=body.token)
    if not email:
        raise HTTPException(status_code=400, detail="Link non valido o scaduto")
    user = crud.get_user_by_email(session=session, email=email)
    if not user:
        # Don't reveal that the user doesn't exist - use same error as invalid token
        raise HTTPException(status_code=400, detail="Link non valido o scaduto")
    elif not user.is_active:
        raise HTTPException(status_code=400, detail="Utente non attivo")
    user_in_update = UserUpdate(password=body.new_password)
    crud.update_user(
        session=session,
        db_user=user,
        user_in=user_in_update,
    )
    return Message(message="Password aggiornata")


@router.post(
    "/password-recovery-html-content/{email}",
    dependencies=[Depends(get_current_active_superuser), MultiUserOnly],
    response_class=HTMLResponse,
)
def recover_password_html_content(email: str, session: SessionDep) -> Any:
    """
    HTML Content for Password Recovery
    """
    user = crud.get_user_by_email(session=session, email=email)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Non esiste un utente con questa email.",
        )
    password_reset_token = generate_password_reset_token(email=email)
    email_data = generate_reset_password_email(
        email_to=user.email, email=email, token=password_reset_token
    )

    return HTMLResponse(
        content=email_data.html_content, headers={"subject:": email_data.subject}
    )
