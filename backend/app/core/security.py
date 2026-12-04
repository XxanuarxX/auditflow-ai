"""Hashing de contraseñas (bcrypt) y tokens de acceso JWT."""

import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import Settings, get_settings

# bcrypt solo usa los primeros 72 bytes; los esquemas rechazan contraseñas más largas.
MAX_PASSWORD_BYTES = 72

# Hash de relleno para gastar el mismo tiempo cuando el usuario no existe.
_DUMMY_HASH = bcrypt.hashpw(b"auditflow-dummy-password", bcrypt.gensalt())


class InvalidTokenError(Exception):
    """El token falta, está mal formado, caducó o no es de esta aplicación."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed_password: str | None) -> bool:
    """Comprueba la contraseña en tiempo similar exista o no el usuario."""
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    try:
        if hashed_password is None:
            bcrypt.checkpw(encoded, _DUMMY_HASH)
            return False
        return bcrypt.checkpw(encoded, hashed_password.encode("ascii"))
    except ValueError:
        # Hash almacenado no válido (por ejemplo, una cuenta sin contraseña utilizable).
        return False


def create_access_token(user_id: uuid.UUID, *, settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, *, settings: Settings | None = None) -> uuid.UUID:
    """Devuelve el id de usuario del token o lanza `InvalidTokenError`."""
    settings = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            # Lista fija: nunca se acepta el algoritmo que declare el propio token.
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise InvalidTokenError("Token inválido o caducado.") from exc
