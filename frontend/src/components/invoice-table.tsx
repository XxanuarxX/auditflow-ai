"use client";

import { ChevronLeft, ChevronRight, Eye, Inbox, Loader2, Search, Trash2 } from "lucide-react";
import { useState } from "react";

import { StatusBadge } from "@/components/status-badge";
import type { InvoiceList, InvoiceSummary } from "@/lib/api";
import { formatDate, formatMoney, formatNumber } from "@/lib/format";

export type StatusFilter = "all" | "processed" | "flagged";

const FILTERS: ReadonlyArray<{ value: StatusFilter; label: string }> = [
  { value: "all", label: "Todas" },
  { value: "processed", label: "Procesadas" },
  { value: "flagged", label: "Con alerta / duplicadas" },
];

interface InvoiceTableProps {
  list: InvoiceList | null;
  loading: boolean;
  statusFilter: StatusFilter;
  search: string;
  deletingId: string | null;
  onStatusFilterChange: (filter: StatusFilter) => void;
  onSearchChange: (value: string) => void;
  onPageChange: (page: number) => void;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

const ICON_BUTTON =
  "inline-flex size-8 items-center justify-center rounded-md border border-line text-muted transition hover:bg-raised hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-50";

function Row({
  invoice,
  deleting,
  onOpen,
  onDelete,
}: {
  invoice: InvoiceSummary;
  deleting: boolean;
  onOpen: () => void;
  onDelete: () => void;
}) {
  const [confirming, setConfirming] = useState(false);

  return (
    <tr className="border-t border-line transition hover:bg-raised/50">
      <td className="max-w-64 px-4 py-3">
        <p className="truncate font-medium" title={invoice.vendor_name}>
          {invoice.vendor_name}
        </p>
        <p className="truncate text-xs text-muted">
          {invoice.invoice_number ? `N.º ${invoice.invoice_number}` : "Sin número"}
          {invoice.tax_id ? ` · ${invoice.tax_id}` : ""}
        </p>
      </td>
      <td className="whitespace-nowrap px-4 py-3 text-muted">{formatDate(invoice.issue_date)}</td>
      <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums">
        {formatMoney(invoice.total_amount, invoice.currency)}
      </td>
      <td className="px-4 py-3">
        <StatusBadge status={invoice.status} isDuplicate={invoice.is_duplicate} />
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center justify-end gap-2">
          {confirming ? (
            <>
              <button
                type="button"
                onClick={() => {
                  setConfirming(false);
                  onDelete();
                }}
                className="rounded-md border border-critical/60 bg-critical/15 px-2.5 py-1.5 text-xs font-medium transition hover:bg-critical/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-critical"
              >
                Eliminar
              </button>
              <button
                type="button"
                onClick={() => setConfirming(false)}
                className="rounded-md border border-line px-2.5 py-1.5 text-xs font-medium text-muted transition hover:bg-raised hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              >
                Cancelar
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={onOpen}
                aria-label={`Ver detalle de la factura de ${invoice.vendor_name}`}
                title="Ver detalle"
                className={ICON_BUTTON}
              >
                <Eye className="size-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => setConfirming(true)}
                disabled={deleting}
                aria-label={`Eliminar la factura de ${invoice.vendor_name}`}
                title="Eliminar"
                className={`${ICON_BUTTON} hover:border-critical/60 hover:text-critical`}
              >
                {deleting ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Trash2 className="size-4" aria-hidden="true" />
                )}
              </button>
            </>
          )}
        </div>
      </td>
    </tr>
  );
}

export function InvoiceTable({
  list,
  loading,
  statusFilter,
  search,
  deletingId,
  onStatusFilterChange,
  onSearchChange,
  onPageChange,
  onOpen,
  onDelete,
}: InvoiceTableProps) {
  const invoices = list?.items ?? [];
  const total = list?.total ?? 0;
  const page = list?.page ?? 1;
  const pageSize = list?.page_size ?? 10;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const firstRow = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const lastRow = Math.min(page * pageSize, total);
  const filtered = statusFilter !== "all" || search.trim() !== "";

  return (
    <section className="rounded-xl border border-line bg-surface">
      <div className="flex flex-col gap-3 p-5 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-semibold">
            Auditoría de facturas
            {loading && <Loader2 className="size-3.5 animate-spin text-muted" aria-label="Cargando" />}
          </h2>
          <p className="mt-0.5 text-xs text-muted">Cada factura se revisa por duplicados y consistencia de importes.</p>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div role="group" aria-label="Filtrar por estado" className="flex rounded-lg border border-line bg-canvas p-0.5">
            {FILTERS.map(({ value, label }) => (
              <button
                key={value}
                type="button"
                aria-pressed={statusFilter === value}
                onClick={() => onStatusFilterChange(value)}
                className={`flex-1 whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
                  statusFilter === value ? "bg-raised text-ink shadow-sm" : "text-muted hover:text-ink"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="relative">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(event) => onSearchChange(event.target.value)}
              placeholder="Buscar proveedor…"
              aria-label="Buscar por proveedor"
              className="w-full rounded-lg border border-line bg-canvas py-1.5 pl-8 pr-3 text-sm placeholder:text-muted focus:border-accent focus:outline-none sm:w-56"
            />
          </div>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-muted">
            <tr className="border-t border-line">
              <th scope="col" className="px-4 py-2.5 font-medium">Proveedor</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Emisión</th>
              <th scope="col" className="px-4 py-2.5 text-right font-medium">Importe</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Estado</th>
              <th scope="col" className="px-4 py-2.5 text-right font-medium">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {invoices.map((invoice) => (
              <Row
                key={invoice.id}
                invoice={invoice}
                deleting={deletingId === invoice.id}
                onOpen={() => onOpen(invoice.id)}
                onDelete={() => onDelete(invoice.id)}
              />
            ))}
          </tbody>
        </table>
      </div>

      {invoices.length === 0 && (
        <div className="flex flex-col items-center border-t border-line px-4 py-12 text-center">
          {list === null && loading ? (
            <Loader2 className="size-6 animate-spin text-muted" aria-label="Cargando facturas" />
          ) : (
            <>
              <Inbox className="size-7 text-muted" aria-hidden="true" />
              <p className="mt-2 text-sm font-medium">
                {filtered ? "Ninguna factura coincide con los filtros" : "Aún no hay facturas"}
              </p>
              <p className="mt-1 text-xs text-muted">
                {filtered ? "Prueba con otro estado o proveedor." : "Sube la primera desde la zona de carga."}
              </p>
            </>
          )}
        </div>
      )}

      <div className="flex items-center justify-between gap-3 border-t border-line px-4 py-3 text-xs text-muted">
        <p className="tabular-nums">
          {total === 0
            ? "0 facturas"
            : `${formatNumber(firstRow)}–${formatNumber(lastRow)} de ${formatNumber(total)}`}
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onPageChange(page - 1)}
            disabled={page <= 1 || loading}
            aria-label="Página anterior"
            className={ICON_BUTTON}
          >
            <ChevronLeft className="size-4" aria-hidden="true" />
          </button>
          <span className="tabular-nums">
            {page} / {pageCount}
          </span>
          <button
            type="button"
            onClick={() => onPageChange(page + 1)}
            disabled={page >= pageCount || loading}
            aria-label="Página siguiente"
            className={ICON_BUTTON}
          >
            <ChevronRight className="size-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </section>
  );
}
