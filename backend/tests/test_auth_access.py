"""Los endpoints protegidos rechazan peticiones sin un token válido."""

import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.models.models import User

INVOICE_ID = uuid.uuid4()

PROTECTED_ROUTES = [
    ("GET", "/api/v1/auth/me"),
    ("GET", "/api/v1/invoices"),
    ("GET", "/api/v1/invoices/stats"),
    ("GET", f"/api/v1/invoices/{INVOICE_ID}"),
    ("DELETE", f"/api/v1/invoices/{INVOICE_ID}"),
    ("POST", "/api/v1/invoices/upload"),
]


class _FakeSession:
    """Sesión mínima: solo resuelve `db.get(User, id)`."""

    def __init__(self, user: User | None) -> None:
        self._user = user

    async def get(self, _model: type[User], user_id: uuid.UUID) -> User | None:
        return self._user if self._user is not None and self._user.id == user_id else None


def _use_session(user: User | None) -> None:
    async def fake_get_db() -> AsyncIterator[_FakeSession]:
        yield _FakeSession(user)

    app.dependency_overrides[get_db] = fake_get_db


@pytest.fixture
def client() -> Iterator[TestClient]:
    _use_session(None)
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize(("method", "path"), PROTECTED_ROUTES)
def test_request_without_token_is_unauthorized(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(("method", "path"), PROTECTED_ROUTES)
def test_request_with_invalid_token_is_unauthorized(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path, headers={"Authorization": "Bearer no-es-un-jwt"})

    assert response.status_code == 401


def test_non_bearer_scheme_is_unauthorized(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Basic dXNlcjpwYXNz"})

    assert response.status_code == 401


def test_valid_token_of_deleted_user_is_unauthorized(client: TestClient) -> None:
    token = create_access_token(uuid.uuid4())

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_valid_token_returns_current_user(client: TestClient) -> None:
    user = User(
        id=uuid.uuid4(),
        email="ana@example.com",
        hashed_password="x",
        full_name="Ana Pérez",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    _use_session(user)
    token = create_access_token(user.id)

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "ana@example.com"
    assert body["full_name"] == "Ana Pérez"
    assert "hashed_password" not in body


def test_health_stays_public(client: TestClient) -> None:
    class _HealthSession:
        async def execute(self, *_: object) -> None:
            return None

    async def fake_get_db() -> AsyncIterator[_HealthSession]:
        yield _HealthSession()

    app.dependency_overrides[get_db] = fake_get_db

    assert client.get("/health").status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "no-es-correo", "password": "clave-segura-1", "full_name": "Ana"},
        {"email": "ana@example.com", "password": "corta", "full_name": "Ana"},
        {"email": "ana@example.com", "password": "x" * 73, "full_name": "Ana"},
        {"email": "ana@example.com", "password": "clave-segura-1", "full_name": "   "},
    ],
)
def test_register_rejects_invalid_data(client: TestClient, payload: dict[str, str]) -> None:
    response = client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 422
