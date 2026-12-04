"""Configuración compartida de Pytest."""

import os

# Valores seguros para tests; deben fijarse antes de importar la app.
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test"
)
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-0123456789abcdef")
