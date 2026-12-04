import type { InvoiceSummary } from "@/lib/api";

const HEADERS = [
  "id",
  "proveedor",
  "id_tributario",
  "numero_factura",
  "fecha_emision",
  "moneda",
  "total",
  "estado",
  "duplicada",
  "motivo_anomalia",
  "fecha_carga",
] as const;

function escapeCell(value: string | number | boolean | null): string {
  let text = value === null ? "" : String(value);
  // Los nombres vienen de documentos externos: se neutralizan las fórmulas
  // para que Excel no las ejecute al abrir el archivo.
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function invoicesToCsv(invoices: readonly InvoiceSummary[]): string {
  const rows = invoices.map((invoice) =>
    [
      invoice.id,
      invoice.vendor_name,
      invoice.tax_id,
      invoice.invoice_number,
      invoice.issue_date,
      invoice.currency,
      // Los importes son numéricos: no pasan por el filtro de fórmulas.
      invoice.total_amount,
      invoice.status,
      invoice.is_duplicate ? "si" : "no",
      invoice.anomaly_reason,
      invoice.created_at,
    ]
      .map((cell, index) => (index === 6 ? String(cell) : escapeCell(cell)))
      .join(","),
  );
  return [HEADERS.join(","), ...rows].join("\r\n");
}

export function downloadCsv(filename: string, csv: string): void {
  // El BOM hace que Excel detecte UTF-8 y muestre bien los acentos.
  const blob = new Blob(["﻿", csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
