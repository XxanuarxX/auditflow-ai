"""Endpoints de autenticación: registro, inicio de sesión, cuenta demo y perfil."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.core.security import create_access_token, hash_password, verify_password
from app.models.models import User
from app.schemas.auth import TokenResponse, UserLogin, UserRead, UserRegister
from app.services.demo_data import DEMO_USER_EMAIL, get_or_create_demo_user

router = APIRouter()


def _token_for(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id), user=UserRead.model_validate(user)
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: DbSession) -> TokenResponse:
    """Crea una cuenta y devuelve su token de acceso."""
    email = payload.email.strip().lower()
    email_taken = HTTPException(status.HTTP_409_CONFLICT, "Ya existe una cuenta con ese correo.")

    if email == DEMO_USER_EMAIL:
        raise email_taken
    existing = await db.execute(select(User.id).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise email_taken

    user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        # Dos registros simultáneos con el mismo correo.
        await db.rollback()
        raise email_taken from exc
    await db.refresh(user)
    return _token_for(user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: DbSession) -> TokenResponse:
    """Valida las credenciales y devuelve un token de acceso."""
    email = payload.email.strip().lower()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()

    # Mismo mensaje y mismo coste exista o no la cuenta, para no revelar correos.
    if not verify_password(payload.password, user.hashed_password if user else None) or user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Correo o contraseña incorrectos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _token_for(user)


@router.post("/demo", response_model=TokenResponse)
async def demo_login(db: DbSession) -> TokenResponse:
    """Entra con la cuenta de demostración compartida, con facturas de ejemplo."""
    return _token_for(await get_or_create_demo_user(db))


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser) -> User:
    return user
