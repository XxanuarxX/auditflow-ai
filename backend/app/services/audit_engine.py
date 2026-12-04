"""Motor de auditoría: detección de duplicados y consistencia matemática."""

import hashlib
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models.models import Invoice, InvoiceStatus
from app.schemas.extraction import ExtractedInvoice

# Diferencia máxima admitida entre la suma de ítems y el total declarado.
TOTAL_TOLERANCE = Decimal("0.05")


@dataclass(frozen=True)
class AuditResult:
    file_hash: str
    status: InvoiceStatus
    is_duplicate: bool
    anomaly_reason: str | None


def compute_file_hash(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def check_math_consistency(data: ExtractedInvoice) -> list[str]:
    """Devuelve la lista de anomalías numéricas de la factura (vacía si cuadra)."""
    problems: list[str] = []

    total = data.total_amount
    if total is None:
        problems.append("No se pudo extraer el importe total de la factura.")
    elif total <= 0:
        problems.append(f"El importe total ({total}) es cero o negativo.")

    for index, item in enumerate(data.items, start=1):
        bad_fields = [
            label
            for label, value in (
                ("cantidad", item.quantity),
                ("precio unitario", item.unit_price),
                ("total de línea", item.total_price),
            )
            if value <= 0
        ]
        if bad_fields:
            problems.append(
                f"El ítem {index} ({item.description!r}) tiene valores en cero o negativos: "
                f"{', '.join(bad_fields)}."
            )

    if not data.items:
        problems.append("No se extrajeron ítems, por lo que el total no se pudo verificar.")
    elif total is not None:
        items_sum = sum((item.total_price for item in data.items), Decimal("0"))
        difference = abs(items_sum - total)
        if difference > TOTAL_TOLERANCE:
            problems.append(
                f"La suma de los ítems ({items_sum}) no coincide con el total declarado "
                f"({total}); la diferencia es {difference}."
            )

    return problems


async def find_duplicate(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    file_hash: str,
    vendor_name: str | None,
    invoice_number: str | None,
) -> Invoice | None:
    """Busca una factura previa del usuario con el mismo archivo o mismo proveedor + número."""
    conditions: list[ColumnElement[bool]] = [Invoice.file_hash == file_hash]
    if vendor_name and invoice_number:
        conditions.append(
            and_(
                func.lower(func.trim(Invoice.vendor_name)) == vendor_name.strip().lower(),
                func.lower(func.trim(Invoice.invoice_number)) == invoice_number.strip().lower(),
            )
        )

    result = await db.execute(
        select(Invoice)
        .where(Invoice.user_id == user_id, or_(*conditions))
        .order_by(Invoice.created_at.asc())
        .limit(1)
    )
    return result.scalar_one_or_none()


def _duplicate_reason(existing: Invoice, file_hash: str) -> str:
    uploaded = existing.created_at.date().isoformat() if existing.created_at else "fecha desconocida"
    if existing.file_hash == file_hash:
        return f"Duplicado: este mismo archivo ya se subió el {uploaded} (factura {existing.id})."
    return (
        f"Duplicado: ya existe la factura n.º {existing.invoice_number} del proveedor "
        f"{existing.vendor_name}, subida el {uploaded} (factura {existing.id})."
    )


async def audit_invoice(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    data: ExtractedInvoice,
    file_bytes: bytes,
) -> AuditResult:
    """Audita una factura extraída y decide su estado final."""
    file_hash = compute_file_hash(file_bytes)
    reasons: list[str] = []

    existing = await find_duplicate(
        db,
        user_id=user_id,
        file_hash=file_hash,
        vendor_name=data.vendor_name,
        invoice_number=data.invoice_number,
    )
    if existing is not None:
        reasons.append(_duplicate_reason(existing, file_hash))

    if not data.vendor_name:
        reasons.append("No se pudo identificar al proveedor.")

    reasons.extend(check_math_consistency(data))

    return AuditResult(
        file_hash=file_hash,
        status=InvoiceStatus.FLAGGED if reasons else InvoiceStatus.PROCESSED,
        is_duplicate=existing is not None,
        anomaly_reason=" ".join(reasons) if reasons else None,
    )
