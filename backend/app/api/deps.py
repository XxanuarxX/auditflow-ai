"""Dependencias compartidas de la API."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import InvalidTokenError, decode_access_token
from app.models.models import User

DbSession = Annotated[AsyncSession, Depends(get_db)]

# auto_error=False para responder 401 (y no 403) cuando falta el header.
_bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> User:
    """Usuario autenticado a partir del header `Authorization: Bearer <token>`."""
    if credentials is None:
        raise _unauthorized("Falta el token de acceso.")
    try:
        user_id = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise _unauthorized("Token inválido o caducado.") from exc

    user = await db.get(User, user_id)
    if user is None:
        raise _unauthorized("El usuario de este token ya no existe.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
