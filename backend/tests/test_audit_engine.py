import hashlib
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.models.models import Invoice, InvoiceStatus
from app.schemas.extraction import ExtractedInvoice, ExtractedItem
from app.services import audit_engine
from app.services.audit_engine import (
    audit_invoice,
    check_math_consistency,
    compute_file_hash,
)

USER_ID = uuid.uuid4()
FILE_BYTES = b"%PDF-1.4 contenido de prueba"


def make_item(total: str, *, quantity: str = "1", unit_price: str | None = None) -> ExtractedItem:
    return ExtractedItem(
        description="Servicio",
        quantity=Decimal(quantity),
        unit_price=Decimal(unit_price if unit_price is not None else total),
        total_price=Decimal(total),
    )


def make_invoice(total: str | None = "150.00", items: list[ExtractedItem] | None = None) -> ExtractedInvoice:
    return ExtractedInvoice(
        vendor_name="Acme S.R.L.",
        invoice_number="F-001",
        total_amount=Decimal(total) if total is not None else None,
        items=items if items is not None else [make_item("100.00"), make_item("50.00")],
    )


def existing_invoice(*, file_hash: str) -> Invoice:
    return Invoice(
        id=uuid.uuid4(),
        user_id=USER_ID,
        vendor_name="Acme S.R.L.",
        invoice_number="F-001",
        file_hash=file_hash,
        created_at=datetime(2026, 1, 15, tzinfo=UTC),
    )


@pytest.fixture
def no_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_find_duplicate(*_: object, **__: object) -> None:
        return None

    monkeypatch.setattr(audit_engine, "find_duplicate", fake_find_duplicate)


def set_duplicate(monkeypatch: pytest.MonkeyPatch, invoice: Invoice) -> None:
    async def fake_find_duplicate(*_: object, **__: object) -> Invoice:
        return invoice

    monkeypatch.setattr(audit_engine, "find_duplicate", fake_find_duplicate)


# ─── Hash ────────────────────────────────────────────────────────
def test_file_hash_is_sha256_hex() -> None:
    assert compute_file_hash(FILE_BYTES) == hashlib.sha256(FILE_BYTES).hexdigest()
    assert len(compute_file_hash(b"")) == 64


# ─── Consistencia matemática ─────────────────────────────────────
def test_consistent_invoice_has_no_problems() -> None:
    assert check_math_consistency(make_invoice()) == []


@pytest.mark.parametrize("total", ["150.05", "149.95"])
def test_difference_within_tolerance_is_accepted(total: str) -> None:
    assert check_math_consistency(make_invoice(total)) == []


@pytest.mark.parametrize("total", ["150.06", "149.94", "200.00"])
def test_difference_beyond_tolerance_is_reported(total: str) -> None:
    problems = check_math_consistency(make_invoice(total))

    assert len(problems) == 1
    assert "no coincide" in problems[0]
    assert "150.00" in problems[0]


@pytest.mark.parametrize("total", ["0", "-25.00"])
def test_zero_or_negative_total_is_reported(total: str) -> None:
    problems = check_math_consistency(make_invoice(total, items=[make_item(total or "0")]))

    assert any("cero o negativo" in problem for problem in problems)


def test_missing_total_is_reported() -> None:
    problems = check_math_consistency(make_invoice(None))

    assert any("importe total" in problem for problem in problems)


def test_item_with_non_positive_values_is_reported() -> None:
    items = [make_item("100.00"), make_item("-10.00", quantity="0")]

    problems = check_math_consistency(make_invoice("90.00", items=items))

    assert len(problems) == 1
    assert "ítem 2" in problems[0]
    assert "cantidad" in problems[0]
    assert "total de línea" in problems[0]


def test_invoice_without_items_cannot_be_verified() -> None:
    problems = check_math_consistency(make_invoice("150.00", items=[]))

    assert any("No se extrajeron ítems" in problem for problem in problems)


# ─── Auditoría completa ──────────────────────────────────────────
@pytest.mark.usefixtures("no_duplicate")
async def test_clean_invoice_is_processed() -> None:
    result = await audit_invoice(None, user_id=USER_ID, data=make_invoice(), file_bytes=FILE_BYTES)  # type: ignore[arg-type]

    assert result.status is InvoiceStatus.PROCESSED
    assert result.is_duplicate is False
    assert result.anomaly_reason is None
    assert result.file_hash == compute_file_hash(FILE_BYTES)


@pytest.mark.usefixtures("no_duplicate")
async def test_math_anomaly_flags_invoice_with_explanation() -> None:
    result = await audit_invoice(
        None, user_id=USER_ID, data=make_invoice("999.00"), file_bytes=FILE_BYTES  # type: ignore[arg-type]
    )

    assert result.status is InvoiceStatus.FLAGGED
    assert result.is_duplicate is False
    assert result.anomaly_reason is not None
    assert "no coincide" in result.anomaly_reason


@pytest.mark.usefixtures("no_duplicate")
async def test_missing_vendor_flags_invoice() -> None:
    data = make_invoice().model_copy(update={"vendor_name": None})

    result = await audit_invoice(None, user_id=USER_ID, data=data, file_bytes=FILE_BYTES)  # type: ignore[arg-type]

    assert result.status is InvoiceStatus.FLAGGED
    assert "proveedor" in (result.anomaly_reason or "")


async def test_same_file_is_flagged_as_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    set_duplicate(monkeypatch, existing_invoice(file_hash=compute_file_hash(FILE_BYTES)))

    result = await audit_invoice(None, user_id=USER_ID, data=make_invoice(), file_bytes=FILE_BYTES)  # type: ignore[arg-type]

    assert result.status is InvoiceStatus.FLAGGED
    assert result.is_duplicate is True
    assert "mismo archivo" in (result.anomaly_reason or "")
    assert "2026-01-15" in (result.anomaly_reason or "")


async def test_same_vendor_and_number_is_flagged_as_duplicate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_duplicate(monkeypatch, existing_invoice(file_hash="0" * 64))

    result = await audit_invoice(None, user_id=USER_ID, data=make_invoice(), file_bytes=FILE_BYTES)  # type: ignore[arg-type]

    assert result.is_duplicate is True
    assert "F-001" in (result.anomaly_reason or "")
    assert "Acme S.R.L." in (result.anomaly_reason or "")


async def test_duplicate_and_math_anomaly_are_both_explained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_duplicate(monkeypatch, existing_invoice(file_hash=compute_file_hash(FILE_BYTES)))

    result = await audit_invoice(
        None, user_id=USER_ID, data=make_invoice("999.00"), file_bytes=FILE_BYTES  # type: ignore[arg-type]
    )

    assert result.is_duplicate is True
    assert "Duplicado" in (result.anomaly_reason or "")
    assert "no coincide" in (result.anomaly_reason or "")
