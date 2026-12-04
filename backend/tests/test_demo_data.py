import uuid
from decimal import Decimal

from app.models.models import InvoiceStatus
from app.services.audit_engine import TOTAL_TOLERANCE
from app.services.demo_data import build_sample_invoices

USER_ID = uuid.uuid4()


def test_sample_data_has_two_valid_invoices_and_one_duplicate() -> None:
    invoices = build_sample_invoices(USER_ID)

    valid = [i for i in invoices if i.status == InvoiceStatus.PROCESSED.value]
    duplicates = [i for i in invoices if i.is_duplicate]

    assert len(invoices) == 3
    assert len(valid) == 2
    assert len(duplicates) == 1
    assert all(i.user_id == USER_ID for i in invoices)
    assert all(not i.is_duplicate and i.anomaly_reason is None for i in valid)


def test_duplicate_points_at_the_original_invoice() -> None:
    invoices = build_sample_invoices(USER_ID)
    duplicate = next(i for i in invoices if i.is_duplicate)
    original = next(i for i in invoices if i.file_hash == duplicate.file_hash and i is not duplicate)

    assert duplicate.status == InvoiceStatus.FLAGGED.value
    assert duplicate.invoice_number == original.invoice_number
    assert duplicate.vendor_name == original.vendor_name
    assert str(original.id) in (duplicate.anomaly_reason or "")
    assert original.created_at < duplicate.created_at


def test_sample_totals_match_their_items() -> None:
    for invoice in build_sample_invoices(USER_ID):
        items_sum = sum((item.total_price for item in invoice.items), Decimal("0"))

        assert invoice.items
        assert invoice.total_amount > 0
        assert abs(items_sum - invoice.total_amount) <= TOTAL_TOLERANCE
        assert len(invoice.file_hash) == 64
