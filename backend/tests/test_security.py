import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "unit-test-secret-0123456789abcdef0123456789abcdef"
SETTINGS = Settings(
    database_url="postgresql+asyncpg://test:test@localhost:5432/test",
    jwt_secret=SECRET,
    jwt_algorithm="HS256",
    access_token_expire_minutes=30,
)
USER_ID = uuid.uuid4()


# ─── Contraseñas ─────────────────────────────────────────────────
def test_hash_is_not_the_password_and_verifies() -> None:
    hashed = hash_password("correcta-123")

    assert hashed != "correcta-123"
    assert hashed.startswith("$2")
    assert verify_password("correcta-123", hashed) is True


def test_wrong_password_is_rejected() -> None:
    assert verify_password("otra-clave", hash_password("correcta-123")) is False


def test_same_password_gets_different_hashes() -> None:
    assert hash_password("correcta-123") != hash_password("correcta-123")


def test_missing_user_never_verifies() -> None:
    assert verify_password("cualquiera", None) is False


def test_unusable_stored_hash_never_verifies() -> None:
    assert verify_password("!", "!") is False


def test_overlong_password_is_rejected_without_error() -> None:
    assert verify_password("x" * 100, hash_password("correcta-123")) is False


# ─── Tokens ──────────────────────────────────────────────────────
def test_token_round_trip_returns_user_id() -> None:
    token = create_access_token(USER_ID, settings=SETTINGS)

    assert decode_access_token(token, settings=SETTINGS) == USER_ID


def test_token_expires_after_configured_minutes() -> None:
    token = create_access_token(USER_ID, settings=SETTINGS)

    payload = jwt.decode(token, SECRET, algorithms=["HS256"])
    assert payload["exp"] - payload["iat"] == 30 * 60


def _encode(payload: dict[str, object], secret: str = SECRET, algorithm: str = "HS256") -> str:
    return jwt.encode(payload, secret, algorithm=algorithm)


def test_expired_token_is_rejected() -> None:
    expired = _encode({"sub": str(USER_ID), "exp": datetime.now(UTC) - timedelta(minutes=1)})

    with pytest.raises(InvalidTokenError):
        decode_access_token(expired, settings=SETTINGS)


def test_token_signed_with_another_secret_is_rejected() -> None:
    forged = _encode(
        {"sub": str(USER_ID), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret="otro-secreto-0123456789abcdef0123456789abcdef",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(forged, settings=SETTINGS)


def test_tampered_token_is_rejected() -> None:
    token = create_access_token(USER_ID, settings=SETTINGS)
    header, payload, signature = token.split(".")
    tampered = ".".join([header, payload[:-2] + ("AA" if payload[-2:] != "AA" else "BB"), signature])

    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered, settings=SETTINGS)


def test_unsigned_token_is_rejected() -> None:
    unsigned = jwt.encode(
        {"sub": str(USER_ID), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        key="",
        algorithm="none",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(unsigned, settings=SETTINGS)


@pytest.mark.parametrize(
    "payload",
    [
        {"sub": str(USER_ID)},  # sin caducidad
        {"exp": datetime.now(UTC) + timedelta(minutes=5)},  # sin usuario
        {"sub": "no-es-un-uuid", "exp": datetime.now(UTC) + timedelta(minutes=5)},
    ],
)
def test_token_with_missing_or_invalid_claims_is_rejected(payload: dict[str, object]) -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(_encode(payload), settings=SETTINGS)


@pytest.mark.parametrize("garbage", ["", "abc", "a.b.c"])
def test_malformed_token_is_rejected(garbage: str) -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(garbage, settings=SETTINGS)
