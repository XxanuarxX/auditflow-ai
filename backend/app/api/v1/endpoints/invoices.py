"""Endpoints de facturas: subida, listado, KPIs, detalle y borrado."""

import re
import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import case, func, select

from app.api.deps import CurrentUser, DbSession
from app.models.models import Invoice, InvoiceItem, InvoiceStatus
from app.schemas.invoice import (
    InvoiceList,
    InvoiceRead,
    InvoiceStats,
    InvoiceSummary,
    VendorSpend,
)
from app.services.ai_extractor import (
    SUPPORTED_MIME_TYPES,
    ExtractionError,
    ExtractionServiceError,
    extract_invoice,
)
from app.services.audit_engine import audit_invoice

router = APIRouter()

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
DEFAULT_CURRENCY = "USD"
UNKNOWN_VENDOR = "Proveedor desconocido"

# Firma inicial del archivo para cada tipo declarado.
_MAGIC_BYTES: dict[str, bytes] = {
    "application/pdf": b"%PDF-",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def _normalize_currency(raw: str | None) -> str:
    code = (raw or "").strip().upper()
    return code if _CURRENCY_RE.match(code) else DEFAULT_CURRENCY


async def _read_validated_upload(file: UploadFile) -> tuple[bytes, str]:
    content_type = (file.content_type or "").lower()
    if content_type not in SUPPORTED_MIME_TYPES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Tipo de archivo no soportado. Usa PDF, PNG o JPEG.",
        )

    # Se lee un byte de más para detectar el exceso sin cargar archivos enormes.
    file_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            413,
            "El archivo supera el tamaño máximo de 10 MB.",
        )
    if not file_bytes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El archivo está vacío.")
    if not file_bytes.startswith(_MAGIC_BYTES[content_type]):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "El contenido del archivo no corresponde al tipo declarado.",
        )
    return file_bytes, content_type


async def _get_owned_invoice(db: DbSession, user_id: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
    result = await db.execute(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.user_id == user_id)
    )
    invoice = result.scalar_one_or_none()
    if invoice is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Factura no encontrada.")
    return invoice


@router.post("/upload", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
async def upload_invoice(file: UploadFile, db: DbSession, user: CurrentUser) -> Invoice:
    """Sube una factura, extrae sus datos, la audita y la guarda."""
    file_bytes, content_type = await _read_validated_upload(file)

    try:
        extraction = await extract_invoice(file_bytes, content_type, file.filename or "factura")
    except ExtractionServiceError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    except ExtractionError as exc:
        raise HTTPException(422, str(exc)) from exc

    data = extraction.data
    audit = await audit_invoice(db, user_id=user.id, data=data, file_bytes=file_bytes)

    invoice = Invoice(
        user_id=user.id,
        vendor_name=(data.vendor_name or UNKNOWN_VENDOR)[:255],
        tax_id=data.tax_id[:64] if data.tax_id else None,
        invoice_number=data.invoice_number[:128] if data.invoice_number else None,
        total_amount=data.total_amount if data.total_amount is not None else Decimal("0"),
        currency=_normalize_currency(data.currency),
        issue_date=data.issue_date,
        status=audit.status.value,
        file_hash=audit.file_hash,
        is_duplicate=audit.is_duplicate,
        anomaly_reason=audit.anomaly_reason,
        raw_extracted_json=extraction.to_raw_json(),
        items=[
            InvoiceItem(
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                total_price=item.total_price,
            )
            for item in data.items
        ],
    )
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    return invoice


@router.get("", response_model=InvoiceList)
async def list_invoices(
    db: DbSession,
    user: CurrentUser,
    status_filter: Annotated[InvoiceStatus | None, Query(alias="status")] = None,
    vendor_name: Annotated[str | None, Query(max_length=255)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> InvoiceList:
    """Lista las facturas del usuario, de la más reciente a la más antigua."""
    filters = [Invoice.user_id == user.id]
    if status_filter is not None:
        filters.append(Invoice.status == status_filter.value)
    if vendor_name and vendor_name.strip():
        escaped = re.sub(r"([\\%_])", r"\\\1", vendor_name.strip())
        filters.append(Invoice.vendor_name.ilike(f"%{escaped}%", escape="\\"))

    total = (await db.execute(select(func.count()).select_from(Invoice).where(*filters))).scalar_one()
    rows = await db.execute(
        select(Invoice)
        .where(*filters)
        .order_by(Invoice.created_at.desc(), Invoice.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return InvoiceList(
        items=[InvoiceSummary.model_validate(invoice) for invoice in rows.scalars()],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=InvoiceStats)
async def invoice_stats(db: DbSession, user: CurrentUser) -> InvoiceStats:
    """KPIs agregados para el dashboard."""
    not_duplicate = Invoice.is_duplicate.is_(False)

    totals = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(case((not_duplicate, Invoice.total_amount), else_=0)), 0
                ),
                func.count(),
                func.count().filter(Invoice.status == InvoiceStatus.PROCESSED.value),
                func.count().filter(Invoice.status == InvoiceStatus.FLAGGED.value),
                func.count().filter(Invoice.is_duplicate.is_(True)),
            ).where(Invoice.user_id == user.id)
        )
    ).one()

    spend_total = func.sum(Invoice.total_amount)
    vendor_rows = await db.execute(
        select(Invoice.vendor_name, spend_total, func.count())
        .where(Invoice.user_id == user.id, not_duplicate)
        .group_by(Invoice.vendor_name)
        .order_by(spend_total.desc(), Invoice.vendor_name)
    )

    return InvoiceStats(
        total_invoiced=Decimal(totals[0]),
        total_invoices=totals[1],
        processed_count=totals[2],
        flagged_count=totals[3],
        duplicate_count=totals[4],
        spend_by_vendor=[
            VendorSpend(vendor_name=name, total_amount=amount, invoice_count=count)
            for name, amount, count in vendor_rows
        ],
    )


@router.get("/{invoice_id}", response_model=InvoiceRead)
async def get_invoice(invoice_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Invoice:
    return await _get_owned_invoice(db, user.id, invoice_id)


@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_invoice(invoice_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Response:
    invoice = await _get_owned_invoice(db, user.id, invoice_id)
    await db.delete(invoice)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
