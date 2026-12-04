from datetime import date
from decimal import Decimal

import pytest

from app.core.config import Settings
from app.services.ai_extractor import ExtractionError, extract_invoice
from app.services.audit_engine import check_math_consistency

DEMO_SETTINGS = Settings(
    database_url="postgresql+asyncpg://test:test@localhost:5432/test",
    jwt_secret="test-secret-not-for-production",
    anthropic_api_key="",
)

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def build_pdf(lines: list[str]) -> bytes:
    """Construye un PDF mínimo de una página con una línea de texto por elemento."""
    text_ops = " T* ".join(f"({line}) Tj" for line in lines)
    stream = f"BT /F1 11 Tf 14 TL 72 760 Td {text_ops} ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = b"%PDF-1.4\n"
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    pdf += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    return pdf


INVOICE_LINES = [
    "Distribuidora Andina S.R.L.",
    "NIT: 1023456789",
    "Factura No: A-2045",
    "Fecha: 15/03/2026",
    "Descripcion Cantidad Precio Total",
    "Papel bond 10 4.50 45.00",
    "Toner negro 2 80.00 160.00",
    "Subtotal 205.00",
    "Total USD 205.00",
]


async def test_demo_mode_reads_real_text_from_pdf() -> None:
    result = await extract_invoice(
        build_pdf(INVOICE_LINES), "application/pdf", "lo-que-sea.pdf", settings=DEMO_SETTINGS
    )

    data = result.data
    assert result.source == "demo_pdf_text"
    assert data.vendor_name == "Distribuidora Andina S.R.L."
    assert data.tax_id == "1023456789"
    assert data.invoice_number == "A-2045"
    assert data.issue_date == date(2026, 3, 15)
    assert data.currency == "USD"
    assert data.total_amount == Decimal("205.00")
    assert [(i.description, i.quantity, i.total_price) for i in data.items] == [
        ("Papel bond", Decimal("10"), Decimal("45.00")),
        ("Toner negro", Decimal("2"), Decimal("160.00")),
    ]
    assert check_math_consistency(data) == []


async def test_demo_mode_keeps_real_inconsistencies_from_pdf() -> None:
    lines = [*INVOICE_LINES[:-1], "Total USD 250.00"]

    result = await extract_invoice(build_pdf(lines), "application/pdf", "x.pdf", settings=DEMO_SETTINGS)

    assert result.data.total_amount == Decimal("250.00")
    assert any("no coincide" in problem for problem in check_math_consistency(result.data))


async def test_pdf_without_readable_text_falls_back_to_generated_data() -> None:
    result = await extract_invoice(
        b"%PDF-1.4 esto no es un pdf valido", "application/pdf", "factura_acme.pdf",
        settings=DEMO_SETTINGS,
    )

    assert result.source == "demo_generated"
    assert result.data.vendor_name is not None
    assert result.data.vendor_name.startswith("Acme")


async def test_image_generates_coherent_data_from_filename() -> None:
    result = await extract_invoice(
        PNG_BYTES, "image/png", "factura_ferreteria_central_00872.png", settings=DEMO_SETTINGS
    )

    data = result.data
    assert result.source == "demo_generated"
    assert data.vendor_name is not None
    assert data.vendor_name.startswith("Ferreteria Central")
    assert data.invoice_number == "F-00872"
    assert len(data.items) >= 2
    assert data.total_amount == sum(item.total_price for item in data.items)
    assert check_math_consistency(data) == []


async def test_generated_data_is_deterministic_per_file() -> None:
    first = await extract_invoice(PNG_BYTES, "image/png", "scan.png", settings=DEMO_SETTINGS)
    again = await extract_invoice(PNG_BYTES, "image/png", "scan.png", settings=DEMO_SETTINGS)
    other = await extract_invoice(PNG_BYTES + b"\x01", "image/png", "scan.png", settings=DEMO_SETTINGS)

    assert first.data == again.data
    assert first.data != other.data


async def test_raw_json_is_serializable_and_records_source() -> None:
    result = await extract_invoice(PNG_BYTES, "image/png", "scan.png", settings=DEMO_SETTINGS)

    raw = result.to_raw_json()
    assert raw["source"] == "demo_generated"
    assert isinstance(raw["data"]["total_amount"], str)


async def test_unsupported_type_is_rejected() -> None:
    with pytest.raises(ExtractionError):
        await extract_invoice(b"GIF89a", "image/gif", "x.gif", settings=DEMO_SETTINGS)
