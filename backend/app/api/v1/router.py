"""Router raíz de la API v1.

`main.py` lo monta bajo `/api/v1`; cada módulo se registra aquí con su prefijo.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, invoices

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(invoices.router, prefix="/invoices", tags=["invoices"])
