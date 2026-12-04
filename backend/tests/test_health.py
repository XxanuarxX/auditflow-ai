from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app


class _FakeSession:
    """Sustituye a la sesión real para no depender de PostgreSQL en los tests."""

    def __init__(self, *, fail: bool) -> None:
        self._fail = fail

    async def execute(self, *_: object) -> None:
        if self._fail:
            raise ConnectionError("database down")


def _override(fail: bool) -> None:
    async def fake_get_db() -> AsyncIterator[_FakeSession]:
        yield _FakeSession(fail=fail)

    app.dependency_overrides[get_db] = fake_get_db


@pytest.fixture
def client() -> Iterator[TestClient]:
    # Sin `with`: no se ejecuta el lifespan, así que no se toca la base de datos.
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_ok_when_database_responds(client: TestClient) -> None:
    _override(fail=False)

    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert isinstance(body["demo_mode"], bool)


def test_health_returns_503_when_database_fails(client: TestClient) -> None:
    _override(fail=True)

    response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "error"
    assert body["database"] == "unavailable"
