"""Cuenta de demostración y sus facturas de ejemplo."""

import hashlib
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Invoice, InvoiceItem, InvoiceStatus, User

DEMO_USER_EMAIL = "demo@auditflow.ai"
# No es un hash bcrypt válido: a la cuenta demo solo se entra por POST /auth/demo.
_UNUSABLE_PASSWORD = "!"

_SampleItem = tuple[str, str, str]  # descripción, cantidad, precio unitario


def _build_invoice(
    *,
    user_id: uuid.UUID,
    vendor_name: str,
    tax_id: str,
    invoice_number: str,
    issue_date: date,
    items: list[_SampleItem],
    file_seed: str,
    created_at: datetime,
) -> Invoice:
    invoice_items = [
        InvoiceItem(
            description=description,
            quantity=Decimal(quantity),
            unit_price=Decimal(unit_price),
            total_price=(Decimal(quantity) * Decimal(unit_price)).quantize(Decimal("0.01")),
        )
        for description, quantity, unit_price in items
    ]
    total = sum((item.total_price for item in invoice_items), Decimal("0"))
    return Invoice(
        id=uuid.uuid4(),
        user_id=user_id,
        vendor_name=vendor_name,
        tax_id=tax_id,
        invoice_number=invoice_number,
        total_amount=total,
        currency="USD",
        issue_date=issue_date,
        status=InvoiceStatus.PROCESSED.value,
        file_hash=hashlib.sha256(file_seed.encode()).hexdigest(),
        is_duplicate=False,
        anomaly_reason=None,
        raw_extracted_json={
            "source": "demo_seed",
            "data": {
                "vendor_name": vendor_name,
                "tax_id": tax_id,
                "invoice_number": invoice_number,
                "issue_date": issue_date.isoformat(),
                "currency": "USD",
                "total_amount": str(total),
                "items": [
                    {"description": d, "quantity": q, "unit_price": p} for d, q, p in items
                ],
            },
        },
        items=invoice_items,
        created_at=created_at,
    )


def build_sample_invoices(user_id: uuid.UUID, *, now: datetime | None = None) -> list[Invoice]:
    """Dos facturas válidas y una tercera que duplica a la primera."""
    now = now or datetime.now(UTC)
    today = now.date()

    cloud_items: list[_SampleItem] = [
        ("Hosting en la nube (mensual)", "1", "420.00"),
        ("Soporte técnico (hora)", "2", "90.00"),
    ]
    cloud = _build_invoice(
        user_id=user_id,
        vendor_name="Nube Andina S.R.L.",
        tax_id="1023456789",
        invoice_number="F-1001",
        issue_date=today - timedelta(days=12),
        items=cloud_items,
        file_seed="auditflow-demo-nube-andina-F-1001",
        created_at=now - timedelta(days=2),
    )
    stationery = _build_invoice(
        user_id=user_id,
        vendor_name="Papelería El Sol Ltda.",
        tax_id="2087654321",
        invoice_number="F-2045",
        issue_date=today - timedelta(days=5),
        items=[("Papel bond (resma)", "10", "4.50"), ("Tóner negro", "2", "80.00")],
        file_seed="auditflow-demo-papeleria-el-sol-F-2045",
        created_at=now - timedelta(days=1),
    )
    duplicate = _build_invoice(
        user_id=user_id,
        vendor_name=cloud.vendor_name,
        tax_id="1023456789",
        invoice_number="F-1001",
        issue_date=today - timedelta(days=12),
        items=cloud_items,
        file_seed="auditflow-demo-nube-andina-F-1001",
        created_at=now,
    )
    duplicate.status = InvoiceStatus.FLAGGED.value
    duplicate.is_duplicate = True
    duplicate.anomaly_reason = (
        f"Duplicado: este mismo archivo ya se subió el {cloud.created_at.date().isoformat()} "
        f"(factura {cloud.id})."
    )
    return [cloud, stationery, duplicate]


async def get_or_create_demo_user(db: AsyncSession) -> User:
    """Devuelve la cuenta demo; la crea si no existe y la rellena si está vacía."""
    query = select(User).where(User.email == DEMO_USER_EMAIL)
    user = (await db.execute(query)).scalar_one_or_none()

    if user is None:
        user = User(
            email=DEMO_USER_EMAIL,
            hashed_password=_UNUSABLE_PASSWORD,
            full_name="Usuario Demo",
        )
        db.add(user)
        try:
            await db.commit()
        except IntegrityError:
            # Otra petición la creó a la vez.
            await db.rollback()
            user = (await db.execute(query)).scalar_one()
        else:
            await db.refresh(user)

    invoice_count = (
        await db.execute(
            select(func.count()).select_from(Invoice).where(Invoice.user_id == user.id)
        )
    ).scalar_one()
    if invoice_count == 0:
        db.add_all(build_sample_invoices(user.id))
        await db.commit()

    return user
