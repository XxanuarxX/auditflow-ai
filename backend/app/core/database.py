"""Conexión asíncrona a PostgreSQL (SQLAlchemy 2.0 + asyncpg)."""

from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

ASYNC_DRIVER = "postgresql+asyncpg"

# Parámetros de libpq/psycopg que asyncpg no acepta como argumentos de conexión.
_UNSUPPORTED_QUERY_PARAMS = ("sslmode", "channel_binding")

# Valores de `sslmode` que exigen TLS; asyncpg los acepta tal cual en `ssl`.
_SSL_REQUIRED_MODES = frozenset({"require", "verify-ca", "verify-full"})


class Base(DeclarativeBase):
    """Clase base declarativa de todos los modelos."""


def normalize_database_url(raw_url: str) -> tuple[URL, dict[str, Any]]:
    """Adapta una URL de PostgreSQL para usarla con asyncpg.

    - Convierte `postgres://` / `postgresql://` a `postgresql+asyncpg://`.
    - Elimina `sslmode` y `channel_binding`, incompatibles con asyncpg.
    - Fuerza TLS (`ssl="require"`) en hosts de Neon, y respeta un `sslmode`
      estricto en cualquier otro host.
    - Desactiva la caché de sentencias preparadas tras el pooler de Neon
      (PgBouncer en modo transacción).

    Devuelve la URL normalizada y los `connect_args` para el motor.
    """
    url = make_url(raw_url)

    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername=ASYNC_DRIVER)

    sslmode = url.query.get("sslmode")
    url = url.difference_update_query(_UNSUPPORTED_QUERY_PARAMS)

    host = (url.host or "").lower()
    connect_args: dict[str, Any] = {}

    if "neon.tech" in host:
        connect_args["ssl"] = "require"
    elif isinstance(sslmode, str) and sslmode in _SSL_REQUIRED_MODES:
        connect_args["ssl"] = sslmode

    if "-pooler" in host:
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4()}__"

    return url, connect_args


def build_engine(raw_url: str) -> AsyncEngine:
    url, connect_args = normalize_database_url(raw_url)
    return create_async_engine(url, connect_args=connect_args, pool_pre_ping=True)


engine: AsyncEngine = build_engine(get_settings().database_url)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """Dependencia de FastAPI: una sesión por petición."""
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """Crea las tablas que falten. No modifica tablas ya existentes."""
    from app.models import models  # noqa: F401  (registra los modelos en Base.metadata)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
