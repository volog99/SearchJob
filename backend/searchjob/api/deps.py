from collections.abc import Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from searchjob.core import security
from searchjob.core.actor import set_actor
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.models import TokenPayload, User

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def _invalid_session() -> HTTPException:
    # 401 = sessione da rifare (l'interfaccia esce); 403 resta per i permessi insufficienti
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sessione non valida: accedi di nuovo",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(session: SessionDep, token: TokenDep) -> User:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise _invalid_session()
    user = session.get(User, token_data.sub)
    if not user or not user.is_active:  # utente cancellato o disattivato: il token non vale più
        raise _invalid_session()
    if token_data.pwd and token_data.pwd != security.password_mark(user.hashed_password):
        raise _invalid_session()  # password cambiata dopo l'accesso: quel token non vale più
    return user


async def _acting_user(request: Request, user: Annotated[User, Depends(get_current_user)]) -> User:
    """Asincrona di proposito: il contesto impostato qui arriva all'endpoint (quello di un thread si perde) e al
    registro del server, anche al traceback che uvicorn scrive per un errore non gestito."""
    set_actor(user.id, f"{request.method} {request.url.path}")
    return user


CurrentUser = Annotated[User, Depends(_acting_user)]


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="Non hai i permessi per questa operazione"
        )
    return current_user


AdminUser = Annotated[User, Depends(get_current_active_superuser)]


def require_multi_user(session: SessionDep) -> None:
    """Rotte degli account (registrazione, password, utenti): esistono solo con «più utenti» acceso."""
    from searchjob.settings.service import get_settings

    if not get_settings(session).multi_user:
        raise HTTPException(404, "Non disponibile: SearchJob è usato da una persona sola, senza password")


MultiUserOnly = Depends(require_multi_user)
