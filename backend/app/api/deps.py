"""Dependencias compartidas de la API."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import User

DEMO_USER_EMAIL = "demo@auditflow.ai"
# No es un hash válido: nadie puede iniciar sesión como el usuario demo.
_UNUSABLE_PASSWORD = "!"

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(db: DbSession) -> User:
    """Usuario de la petición.

    Mientras no exista autenticación, todas las peticiones usan el usuario demo,
    que se crea la primera vez. Al añadir JWT solo hay que cambiar esta función.
    """
    query = select(User).where(User.email == DEMO_USER_EMAIL)
    user = (await db.execute(query)).scalar_one_or_none()
    if user is not None:
        return user

    user = User(
        email=DEMO_USER_EMAIL,
        hashed_password=_UNUSABLE_PASSWORD,
        full_name="Usuario Demo",
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        # Otra petición lo creó a la vez.
        await db.rollback()
        return (await db.execute(query)).scalar_one()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
