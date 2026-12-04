"""Configuración central de la aplicación, cargada desde variables de entorno."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno tipadas. Ver `.env.example` en la raíz del repo."""

    model_config = SettingsConfigDict(
        # Permite ejecutar desde `backend/` o desde la raíz del repositorio.
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AuditFlow AI"
    environment: str = "development"

    database_url: str

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"

    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Lista separada por comas.
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def demo_mode(self) -> bool:
        """Sin clave de Anthropic, la extracción usa datos precargados."""
        return not self.anthropic_api_key.strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
