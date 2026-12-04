"""Datos extraídos de una factura, antes de auditarlos y persistirlos."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

# Deben caber en las columnas Numeric(12, 2) / Numeric(12, 3) de la base de datos.
ExtractedMoney = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
ExtractedQuantity = Annotated[Decimal, Field(max_digits=12, decimal_places=3)]

ExtractionSource = Literal["claude", "demo_pdf_text", "demo_generated"]


class ExtractedItem(BaseModel):
    description: str
    quantity: ExtractedQuantity
    unit_price: ExtractedMoney
    total_price: ExtractedMoney


class ExtractedInvoice(BaseModel):
    vendor_name: str | None = None
    tax_id: str | None = None
    invoice_number: str | None = None
    issue_date: date | None = None
    currency: str | None = None
    total_amount: ExtractedMoney | None = None
    items: list[ExtractedItem] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    data: ExtractedInvoice
    source: ExtractionSource

    def to_raw_json(self) -> dict[str, Any]:
        """Representación serializable para guardar en `raw_extracted_json`."""
        return {"source": self.source, "data": self.data.model_dump(mode="json")}
