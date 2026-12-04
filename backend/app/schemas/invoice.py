"""Esquemas Pydantic v2 para facturas y sus ítems."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.models import InvoiceStatus

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
Quantity = Annotated[Decimal, Field(max_digits=12, decimal_places=3, gt=0)]
CurrencyCode = Annotated[str, Field(pattern=r"^[A-Z]{3}$", description="Código ISO 4217")]
Sha256Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$", description="SHA-256 del archivo")]


# ─── Ítems ───────────────────────────────────────────────────────
class InvoiceItemBase(BaseModel):
    description: str = Field(min_length=1)
    quantity: Quantity
    unit_price: Money
    total_price: Money


class InvoiceItemCreate(InvoiceItemBase):
    model_config = ConfigDict(extra="forbid")


class InvoiceItemRead(InvoiceItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_id: uuid.UUID


# ─── Facturas ────────────────────────────────────────────────────
class InvoiceBase(BaseModel):
    vendor_name: str = Field(min_length=1, max_length=255)
    tax_id: str | None = Field(default=None, max_length=64)
    invoice_number: str | None = Field(default=None, max_length=128)
    total_amount: Money
    currency: CurrencyCode = "USD"
    issue_date: date | None = None


class InvoiceCreate(InvoiceBase):
    """Datos para registrar una factura. El `user_id` sale del usuario autenticado."""

    model_config = ConfigDict(extra="forbid")

    file_hash: Sha256Hex
    raw_extracted_json: dict[str, Any] | None = None
    items: list[InvoiceItemCreate] = Field(default_factory=list)


class InvoiceSummary(InvoiceBase):
    """Vista resumida para listados (sin ítems ni JSON crudo)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: InvoiceStatus
    is_duplicate: bool
    anomaly_reason: str | None
    created_at: datetime


class InvoiceRead(InvoiceSummary):
    """Detalle completo de una factura."""

    user_id: uuid.UUID
    file_hash: str
    raw_extracted_json: dict[str, Any] | None
    items: list[InvoiceItemRead]


class VendorSpend(BaseModel):
    vendor_name: str
    total_amount: Decimal
    invoice_count: int


class InvoiceStats(BaseModel):
    """KPIs del dashboard. Los importes excluyen las facturas duplicadas."""

    total_invoiced: Decimal
    total_invoices: int
    processed_count: int
    flagged_count: int
    duplicate_count: int
    spend_by_vendor: list[VendorSpend]


class InvoiceList(BaseModel):
    """Respuesta paginada del listado de facturas."""

    items: list[InvoiceSummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
