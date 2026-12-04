"""Extracción estructurada de facturas.

Con `ANTHROPIC_API_KEY` configurada se usa Claude (visión / documentos) con
salida estructurada. Sin clave se usa el modo Demo: texto real del PDF con
`pypdf` cuando es posible y, si no, datos realistas y deterministas derivados
del nombre del archivo.
"""

import asyncio
import base64
import hashlib
import io
import logging
import random
import re
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import PurePath

import anthropic
from pydantic import BaseModel, Field, ValidationError
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.config import Settings, get_settings
from app.schemas.extraction import ExtractedInvoice, ExtractedItem, ExtractionResult

logger = logging.getLogger(__name__)

PDF_MIME = "application/pdf"
IMAGE_MIMES = frozenset({"image/png", "image/jpeg"})
SUPPORTED_MIME_TYPES = frozenset({PDF_MIME, *IMAGE_MIMES})

_CENTS = Decimal("0.01")
_MILLIS = Decimal("0.001")


class ExtractionError(Exception):
    """No se pudieron extraer datos utilizables del archivo."""


class ExtractionServiceError(ExtractionError):
    """El proveedor de IA falló o no está disponible (reintentar más tarde)."""


# ─── Punto de entrada ────────────────────────────────────────────
async def extract_invoice(
    file_bytes: bytes,
    content_type: str,
    filename: str,
    *,
    settings: Settings | None = None,
) -> ExtractionResult:
    """Extrae los datos de una factura en PDF, PNG o JPEG."""
    if content_type not in SUPPORTED_MIME_TYPES:
        raise ExtractionError(f"Tipo de archivo no soportado: {content_type}")

    settings = settings or get_settings()
    if settings.demo_mode:
        # pypdf es síncrono y puede tardar con PDFs grandes.
        return await asyncio.to_thread(_extract_demo, file_bytes, content_type, filename)
    return await _extract_with_claude(file_bytes, content_type, settings)


# ─── Claude ──────────────────────────────────────────────────────
class _LLMItem(BaseModel):
    description: str
    quantity: float
    unit_price: float
    total_price: float


class _LLMInvoice(BaseModel):
    """Esquema que rellena el modelo. Tipos simples para la salida estructurada."""

    vendor_name: str | None = Field(description="Razón social del emisor de la factura")
    tax_id: str | None = Field(description="Identificación tributaria del emisor (NIT, RUC, RFC, CIF, VAT…)")
    invoice_number: str | None = Field(description="Número o folio de la factura")
    issue_date: str | None = Field(description="Fecha de emisión en formato YYYY-MM-DD")
    currency: str | None = Field(description="Código ISO 4217 de la moneda, por ejemplo USD, EUR, BOB")
    total_amount: float | None = Field(description="Importe total a pagar, impuestos incluidos")
    items: list[_LLMItem] = Field(description="Líneas de detalle de la factura")


_SYSTEM_PROMPT = (
    "Eres un extractor de datos de facturas para una plataforma de auditoría financiera. "
    "Lee el documento adjunto y devuelve sus datos tal como aparecen. "
    "Los importes son números sin símbolo de moneda ni separador de miles. "
    "Si un dato no aparece en el documento, devuelve null en lugar de inferirlo: "
    "los datos se auditan después y un valor inventado ocultaría una anomalía real."
)

_USER_PROMPT = "Extrae los datos de esta factura."


def _file_block(file_bytes: bytes, content_type: str) -> dict[str, object]:
    data = base64.standard_b64encode(file_bytes).decode("ascii")
    block_type = "document" if content_type == PDF_MIME else "image"
    return {
        "type": block_type,
        "source": {"type": "base64", "media_type": content_type, "data": data},
    }


async def _extract_with_claude(
    file_bytes: bytes, content_type: str, settings: Settings
) -> ExtractionResult:
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    try:
        response = await client.beta.messages.parse(
            model=settings.anthropic_model,
            max_tokens=16000,
            system=_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        _file_block(file_bytes, content_type),  # type: ignore[list-item]
                        {"type": "text", "text": _USER_PROMPT},
                    ],
                }
            ],
            output_format=_LLMInvoice,
            # Si los clasificadores de seguridad rechazan la petición, la API la
            # reintenta en un modelo alternativo dentro de la misma llamada.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as exc:
        raise ExtractionServiceError("La clave de la API de Anthropic no es válida.") from exc
    except anthropic.RateLimitError as exc:
        raise ExtractionServiceError("Límite de peticiones de la API de Anthropic alcanzado.") from exc
    except anthropic.BadRequestError as exc:
        # Archivo ilegible, demasiado grande o con demasiadas páginas.
        raise ExtractionError("La IA no pudo procesar el archivo enviado.") from exc
    except anthropic.APIStatusError as exc:
        raise ExtractionServiceError(f"Error de la API de Anthropic ({exc.status_code}).") from exc
    except anthropic.APIConnectionError as exc:
        raise ExtractionServiceError("No se pudo conectar con la API de Anthropic.") from exc
    finally:
        await client.close()

    if response.stop_reason == "refusal":
        raise ExtractionError("La IA rechazó procesar este documento.")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("La factura es demasiado larga para extraerla completa.")

    parsed = response.parsed_output
    if parsed is None:
        raise ExtractionError("La IA no devolvió datos estructurados.")

    return ExtractionResult(data=_from_llm(parsed), source="claude")


def _from_llm(parsed: _LLMInvoice) -> ExtractedInvoice:
    try:
        return ExtractedInvoice(
            vendor_name=_clean(parsed.vendor_name),
            tax_id=_clean(parsed.tax_id),
            invoice_number=_clean(parsed.invoice_number),
            issue_date=_parse_date(parsed.issue_date) if parsed.issue_date else None,
            currency=_clean(parsed.currency),
            total_amount=_money(parsed.total_amount) if parsed.total_amount is not None else None,
            items=[
                ExtractedItem(
                    description=item.description.strip(),
                    quantity=_quantity(item.quantity),
                    unit_price=_money(item.unit_price),
                    total_price=_money(item.total_price),
                )
                for item in parsed.items
            ],
        )
    except (ValidationError, InvalidOperation) as exc:
        raise ExtractionError("Los datos extraídos tienen valores fuera de rango.") from exc


# ─── Modo Demo ───────────────────────────────────────────────────
def _extract_demo(file_bytes: bytes, content_type: str, filename: str) -> ExtractionResult:
    if content_type == PDF_MIME:
        from_text = _parse_invoice_text(_read_pdf_text(file_bytes))
        if from_text is not None:
            return ExtractionResult(data=from_text, source="demo_pdf_text")
    return ExtractionResult(
        data=_generate_demo_invoice(file_bytes, filename), source="demo_generated"
    )


def _read_pdf_text(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except (PyPdfError, ValueError, KeyError, OSError):
        logger.info("No se pudo leer texto del PDF; se usarán datos de demostración")
        return ""


_INVOICE_NUMBER_RE = re.compile(
    r"(?:factura|invoice)\s*(?:n[°ºo]\.?|no\.?|num(?:ero|\.)?|número|number|#)?\s*[:#]?\s*"
    r"([A-Z0-9]+(?:[-/][A-Z0-9]+)*)",
    re.IGNORECASE,
)
_TAX_ID_RE = re.compile(
    r"\b(?:NIT|RUC|RFC|CIF|NIF|CUIT|RUT|VAT|EIN|TAX\s*ID)\b\.?\s*(?:n[°ºo]\.?)?\s*[:#]?\s*"
    r"([A-Z0-9][A-Z0-9.\-]{4,})",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4})\b")
_TOTAL_RE = re.compile(r"^(?!.*sub\s*-?total).*\btotal\b[^\d\-]*(-?[\d.,]*\d)", re.IGNORECASE)
_ITEM_RE = re.compile(r"^(.+?)\s+(\d+(?:[.,]\d+)?)\s+\D{0,4}?([\d.,]*\d)\s+\D{0,4}?([\d.,]*\d)$")
_CURRENCY_CODES = ("USD", "EUR", "BOB", "MXN", "COP", "PEN", "ARS", "CLP", "BRL", "GBP")
_CURRENCY_SYMBOLS = (("€", "EUR"), ("£", "GBP"), ("Bs", "BOB"), ("S/", "PEN"), ("R$", "BRL"), ("$", "USD"))
_HEADER_WORDS = re.compile(r"factura|invoice|fecha|date|total|página|page", re.IGNORECASE)


def _parse_invoice_text(text: str) -> ExtractedInvoice | None:
    """Interpreta el texto de un PDF. Devuelve None si no parece una factura legible."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return None

    items: list[ExtractedItem] = []
    total: Decimal | None = None
    for line in lines:
        total_match = _TOTAL_RE.match(line)
        if total_match:
            total = _parse_amount(total_match.group(1)) or total
            continue
        item_match = _ITEM_RE.match(line)
        if item_match and not _HEADER_WORDS.search(item_match.group(1)):
            item = _item_from_match(item_match)
            if item is not None:
                items.append(item)

    if total is None and items:
        total = sum((item.total_price for item in items), Decimal("0"))
    if total is None:
        return None  # Sin importe no hay nada fiable que auditar.

    number_match = next(
        (m for m in _INVOICE_NUMBER_RE.finditer(text) if any(c.isdigit() for c in m.group(1))),
        None,
    )
    tax_match = _TAX_ID_RE.search(text)
    date_match = _DATE_RE.search(text)
    vendor = next((line for line in lines if not _HEADER_WORDS.search(line)), None)

    try:
        return ExtractedInvoice(
            vendor_name=vendor[:255] if vendor else None,
            tax_id=tax_match.group(1) if tax_match else None,
            invoice_number=number_match.group(1) if number_match else None,
            issue_date=_parse_date(date_match.group(1)) if date_match else None,
            currency=_detect_currency(text),
            total_amount=total,
            items=items,
        )
    except ValidationError:
        return None


def _item_from_match(match: re.Match[str]) -> ExtractedItem | None:
    quantity = _parse_amount(match.group(2))
    unit_price = _parse_amount(match.group(3))
    total_price = _parse_amount(match.group(4))
    if quantity is None or unit_price is None or total_price is None:
        return None
    try:
        return ExtractedItem(
            description=match.group(1).strip(),
            quantity=quantity.quantize(_MILLIS, ROUND_HALF_UP),
            unit_price=unit_price,
            total_price=total_price,
        )
    except ValidationError:
        return None


def _detect_currency(text: str) -> str | None:
    upper = text.upper()
    for code in _CURRENCY_CODES:
        if re.search(rf"\b{code}\b", upper):
            return code
    for symbol, code in _CURRENCY_SYMBOLS:
        if symbol in text:
            return code
    return None


_DEMO_CATALOG: tuple[tuple[str, int, int], ...] = (
    ("Licencia de software (mensual)", 40, 400),
    ("Servicio de consultoría (hora)", 60, 180),
    ("Hosting en la nube", 80, 900),
    ("Soporte técnico", 50, 350),
    ("Material de oficina", 5, 60),
    ("Mantenimiento de equipos", 90, 600),
    ("Servicio de mensajería", 10, 80),
    ("Capacitación del personal", 150, 1200),
    ("Publicidad digital", 100, 1500),
    ("Suscripción a herramientas", 15, 120),
)
_DEMO_SUFFIXES = ("S.R.L.", "S.A.", "Ltda.", "Consultores", "Servicios")
_FILENAME_NOISE = frozenset(
    {"factura", "facturas", "invoice", "inv", "scan", "escaneo", "img", "image", "imagen",
     "doc", "document", "documento", "copy", "copia", "final", "pdf", "png", "jpg", "jpeg"}
)


def _generate_demo_invoice(file_bytes: bytes, filename: str) -> ExtractedInvoice:
    """Genera una factura coherente y determinista para el mismo archivo."""
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    stem = PurePath(filename).stem
    rng = random.Random(f"{stem.lower()}:{file_hash}")

    words = [w for w in re.split(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]+", stem) if len(w) > 1]
    name_words = [w.capitalize() for w in words if w.lower() not in _FILENAME_NOISE][:3]
    base_name = " ".join(name_words) if name_words else "Proveedor Demo"
    vendor_name = f"{base_name} {rng.choice(_DEMO_SUFFIXES)}"

    digits = re.findall(r"\d{3,}", stem)
    invoice_number = f"F-{digits[-1]}" if digits else f"F-{rng.randint(1000, 99999):05d}"

    items: list[ExtractedItem] = []
    for description, low, high in rng.sample(_DEMO_CATALOG, k=rng.randint(2, 4)):
        quantity = Decimal(rng.randint(1, 8))
        unit_price = Decimal(rng.randint(low * 100, high * 100)) / 100
        items.append(
            ExtractedItem(
                description=description,
                quantity=quantity,
                unit_price=unit_price,
                total_price=(quantity * unit_price).quantize(_CENTS, ROUND_HALF_UP),
            )
        )

    return ExtractedInvoice(
        vendor_name=vendor_name,
        tax_id=str(rng.randint(1_000_000_000, 9_999_999_999)),
        invoice_number=invoice_number,
        issue_date=date.today() - timedelta(days=rng.randint(1, 90)),
        currency="USD",
        total_amount=sum((item.total_price for item in items), Decimal("0")),
        items=items,
    )


# ─── Utilidades de conversión ────────────────────────────────────
def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _money(value: float) -> Decimal:
    return Decimal(str(value)).quantize(_CENTS, ROUND_HALF_UP)


def _quantity(value: float) -> Decimal:
    return Decimal(str(value)).quantize(_MILLIS, ROUND_HALF_UP)


def _parse_amount(raw: str) -> Decimal | None:
    """Convierte '1,234.56' o '1.234,56' en Decimal con dos decimales."""
    text = re.sub(r"[^\d.,\-]", "", raw)
    if "," in text and "." in text:
        decimal_sep = "," if text.rfind(",") > text.rfind(".") else "."
        thousands_sep = "." if decimal_sep == "," else ","
        text = text.replace(thousands_sep, "").replace(decimal_sep, ".")
    elif "," in text:
        text = text.replace(",", ".") if re.search(r",\d{1,2}$", text) else text.replace(",", "")
    elif text.count(".") > 1:
        text = text.replace(".", "")
    try:
        return Decimal(text).quantize(_CENTS, ROUND_HALF_UP)
    except InvalidOperation:
        return None


def _parse_date(raw: str) -> date | None:
    value = raw.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None
