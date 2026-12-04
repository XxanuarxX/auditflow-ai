"""Validaciones de la subida que ocurren antes de tocar la IA o la base de datos."""

import uuid
from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.api.v1.endpoints.invoices import MAX_UPLOAD_BYTES
from app.core.database import get_db
from app.main import app
from app.models.models import User

UPLOAD_URL = "/api/v1/invoices/upload"


@pytest.fixture
def client() -> Iterator[TestClient]:
    async def fake_get_db() -> AsyncIterator[None]:
        yield None

    async def fake_user() -> User:
        return User(id=uuid.uuid4(), email="test@example.com", hashed_password="!", full_name="Test")

    app.dependency_overrides[get_db] = fake_get_db
    app.dependency_overrides[get_current_user] = fake_user
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_rejects_unsupported_content_type(client: TestClient) -> None:
    response = client.post(UPLOAD_URL, files={"file": ("notas.txt", b"hola", "text/plain")})

    assert response.status_code == 415


def test_rejects_content_that_does_not_match_declared_type(client: TestClient) -> None:
    response = client.post(UPLOAD_URL, files={"file": ("falso.pdf", b"MZ ejecutable", "application/pdf")})

    assert response.status_code == 415


def test_rejects_empty_file(client: TestClient) -> None:
    response = client.post(UPLOAD_URL, files={"file": ("vacio.pdf", b"", "application/pdf")})

    assert response.status_code == 400


def test_rejects_file_over_10_mb(client: TestClient) -> None:
    too_big = b"%PDF-" + b"0" * MAX_UPLOAD_BYTES

    response = client.post(UPLOAD_URL, files={"file": ("grande.pdf", too_big, "application/pdf")})

    assert response.status_code == 413


def test_requires_a_file(client: TestClient) -> None:
    response = client.post(UPLOAD_URL)

    assert response.status_code == 422
