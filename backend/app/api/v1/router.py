"""Router raíz de la API v1.

Los routers de cada módulo (auth, invoices, analytics) se registran aquí
a medida que se implementan.
"""

from fastapi import APIRouter

api_router = APIRouter()
