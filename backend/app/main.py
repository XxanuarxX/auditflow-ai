"""Punto de entrada de la API de AuditFlow AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.api.v1.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


class HealthResponse(BaseModel):
    status: str
    environment: str
    demo_mode: bool


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health() -> HealthResponse:
    """Comprobación de vida usada por Docker y por el frontend."""
    return HealthResponse(
        status="ok",
        environment=settings.environment,
        demo_mode=settings.demo_mode,
    )
