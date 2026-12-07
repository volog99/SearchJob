import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import col, func, select

from searchjob import crud
from searchjob.api.deps import (
    CurrentUser,
    MultiUserOnly,
    SessionDep,
    get_current_active_superuser,
)
from searchjob.core.config import settings
from searchjob.core.security import (
    create_access_token,
    get_password_hash,
    verify_password,
)
from searchjob.models import (
    Message,
    UpdatePassword,
    User,
    UserCreate,
    UserPublic,
    UserRegister,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)
from searchjob.profiles.delete import owner_cleanup
from searchjob.settings.service import get_settings
from searchjob.utils import generate_new_account_email, send_email

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/",
    dependencies=[Depends(get_current_active_superuser), MultiUserOnly],
    response_model=UsersPublic,
)
def read_users(session: SessionDep, skip: int = 0, limit: int = 100) -> Any:
    """
    Retrieve users.
    """

    count_statement = select(func.count()).select_from(User)
    count = session.exec(count_statement).one()

    statement = (
        select(User).order_by(col(User.created_at).desc()).offset(skip).limit(limit)
    )
    users = session.exec(statement).all()

    users_public = [UserPublic.model_validate(user) for user in users]
    return UsersPublic(data=users_public, count=count)


@router.post(
    "/", dependencies=[Depends(get_current_active_superuser), MultiUserOnly], response_model=UserPublic
)
def create_user(*, session: SessionDep, user_in: UserCreate) -> Any:
    """
    Create new user.
    """
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="Esiste già un utente con questa email",
        )

    user = crud.create_user(session=session, user_create=user_in)
    if settings.emails_enabled and user_in.email:
        email_data = generate_new_account_email(
            email_to=user_in.email, username=user_in.email, password=user_in.password
        )
        send_email(
            email_to=user_in.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return user


@router.patch("/me", response_model=UserPublic)
def update_user_me(
    *, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> Any:
    """
    Update own user.
    """

    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(
                status_code=409, detail="Esiste già un utente con questa email"
            )
    user_data = user_in.model_dump(exclude_unset=True)
    if user_data.get("date_format", "") is None:
        user_data.pop("date_format")  # la colonna non ammette vuoto: null = nessun cambiamento
    current_user.sqlmodel_update(user_data)
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user


class UserPasswordChanged(BaseModel):
    message: str
    access_token: str  # i token di prima non valgono più: questo tiene aperta la sessione di chi ha cambiato


@router.patch("/me/password", response_model=UserPasswordChanged, dependencies=[MultiUserOnly])
def update_password_me(
    *, session: SessionDep, body: UpdatePassword, current_user: CurrentUser
) -> Any:
    """
    Update own password.
    """
    verified, _ = verify_password(body.current_password, current_user.hashed_password)
    if not verified:
        raise HTTPException(status_code=400, detail="Password errata")
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=400, detail="La nuova password deve essere diversa da quella attuale"
        )
    hashed_password = get_password_hash(body.new_password)
    current_user.hashed_password = hashed_password
    session.add(current_user)
    session.commit()
    token = create_access_token(current_user.id, timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
                                hashed_password=hashed_password)
    return UserPasswordChanged(message="Password aggiornata", access_token=token)


@router.get("/me", response_model=UserPublic)
def read_user_me(current_user: CurrentUser) -> Any:
    """
    Get current user.
    """
    return current_user


@router.delete("/me", response_model=Message, dependencies=[MultiUserOnly])
def delete_user_me(session: SessionDep, current_user: CurrentUser) -> Any:
    """
    Delete own user.
    """
    if current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="L'amministratore non può eliminare il proprio account"
        )
    cleanup = owner_cleanup(session, current_user.id)
    session.delete(current_user)
    session.commit()
    cleanup()  # file e segreti dei suoi profili: non vanno via con le righe
    return Message(message="Utente eliminato")


class SignupOpen(BaseModel):
    open: bool


@router.get("/signup-open", response_model=SignupOpen)
def signup_open(session: SessionDep) -> SignupOpen:
    """Pubblica: dice alla pagina di accesso se la registrazione è aperta."""
    app = get_settings(session)
    return SignupOpen(open=app.allow_signup and app.multi_user)  # utente unico: registrazione chiusa


@router.post("/signup", response_model=UserPublic, dependencies=[MultiUserOnly])
def register_user(session: SessionDep, user_in: UserRegister) -> Any:
    """Registrazione libera: solo se l'amministratore l'ha aperta nelle Impostazioni."""
    if not get_settings(session).allow_signup:
        raise HTTPException(status_code=403, detail="La registrazione è chiusa: chiedi all'amministratore di crearti un utente")
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="Esiste già un utente con questa email",
        )
    user_create = UserCreate.model_validate(user_in)
    user = crud.create_user(session=session, user_create=user_create)
    return user


@router.get("/{user_id}", response_model=UserPublic, dependencies=[MultiUserOnly])
def read_user_by_id(
    user_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> Any:
    """
    Get a specific user by id.
    """
    user = session.get(User, user_id)
    if user == current_user:
        return user
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403,
            detail="Non hai i permessi per questa operazione",
        )
    if user is None:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    return user


@router.patch(
    "/{user_id}",
    dependencies=[Depends(get_current_active_superuser), MultiUserOnly],
    response_model=UserPublic,
)
def update_user(
    *,
    session: SessionDep,
    user_id: uuid.UUID,
    user_in: UserUpdate,
) -> Any:
    """
    Update a user.
    """

    db_user = session.get(User, user_id)
    if not db_user:
        raise HTTPException(
            status_code=404,
            detail="Utente non trovato",
        )
    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != user_id:
            raise HTTPException(
                status_code=409, detail="Esiste già un utente con questa email"
            )

    db_user = crud.update_user(session=session, db_user=db_user, user_in=user_in)
    return db_user


@router.delete("/{user_id}", dependencies=[Depends(get_current_active_superuser), MultiUserOnly])
def delete_user(
    session: SessionDep, current_user: CurrentUser, user_id: uuid.UUID
) -> Message:
    """
    Delete a user.
    """
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    if user == current_user:
        raise HTTPException(
            status_code=403, detail="L'amministratore non può eliminare il proprio account"
        )
    cleanup = owner_cleanup(session, user.id)
    session.delete(user)
    session.commit()
    cleanup()  # file e segreti dei suoi profili: non vanno via con le righe
    return Message(message="Utente eliminato")
