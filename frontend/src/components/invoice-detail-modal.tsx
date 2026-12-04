"use client";

import { AlertTriangle, Check, Copy, Loader2, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { StatusBadge } from "@/components/status-badge";
import { errorMessage, getInvoice, type Invoice } from "@/lib/api";
import { formatDate, formatDateTime, formatMoney, formatQuantity } from "@/lib/format";

type DetailState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; invoice: Invoice };

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium">{children}</dd>
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Sin permiso de portapapeles: el hash sigue visible para copiarlo a mano.
    }
  }

  return (
    <button
      type="button"
      onClick={() => void copy()}
      aria-label="Copiar hash"
      title={copied ? "Copiado" : "Copiar"}
      className="inline-flex size-7 shrink-0 items-center justify-center rounded-md border border-line text-muted transition hover:bg-raised hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
    >
      {copied ? <Check className="size-3.5 text-good" aria-hidden="true" /> : <Copy className="size-3.5" aria-hidden="true" />}
    </button>
  );
}

function InvoiceBody({ invoice }: { invoice: Invoice }) {
  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <Field label="N.º de factura">{invoice.invoice_number ?? "—"}</Field>
        <Field label="ID tributario">{invoice.tax_id ?? "—"}</Field>
        <Field label="Fecha de emisión">{formatDate(invoice.issue_date)}</Field>
        <Field label="Importe total">
          <span className="tabular-nums">{formatMoney(invoice.total_amount, invoice.currency)}</span>
        </Field>
        <Field label="Moneda">{invoice.currency}</Field>
        <Field label="Subida">{formatDateTime(invoice.created_at)}</Field>
      </dl>

      {invoice.anomaly_reason && (
        <div className="flex gap-3 rounded-lg border border-warning/40 bg-warning/10 p-4">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
          <div>
            <p className="text-sm font-semibold">Motivo de la anomalía</p>
            <p className="mt-1 text-sm leading-relaxed">{invoice.anomaly_reason}</p>
          </div>
        </div>
      )}

      <div>
        <h3 className="text-sm font-semibold">Ítems extraídos ({invoice.items.length})</h3>
        {invoice.items.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No se extrajeron ítems de este documento.</p>
        ) : (
          <div className="mt-2 overflow-x-auto rounded-lg border border-line">
            <table className="w-full min-w-[480px] text-left text-sm">
              <thead className="bg-raised text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">Descripción</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Cant.</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">P. unitario</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Total</th>
                </tr>
              </thead>
              <tbody>
                {invoice.items.map((item) => (
                  <tr key={item.id} className="border-t border-line">
                    <td className="px-3 py-2">{item.description}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{formatQuantity(item.quantity)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatMoney(item.unit_price, invoice.currency)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatMoney(item.total_price, invoice.currency)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div>
        <h3 className="text-sm font-semibold">Hash del archivo (SHA-256)</h3>
        <div className="mt-2 flex items-center gap-2 rounded-lg border border-line bg-canvas px-3 py-2">
          <code className="min-w-0 flex-1 break-all font-mono text-xs text-muted">{invoice.file_hash}</code>
          <CopyButton text={invoice.file_hash} />
        </div>
      </div>

      <details className="group rounded-lg border border-line">
        <summary className="cursor-pointer select-none px-3 py-2 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
          JSON extraído
        </summary>
        <pre className="max-h-72 overflow-auto border-t border-line bg-canvas p-3 font-mono text-xs leading-relaxed text-muted">
          {invoice.raw_extracted_json
            ? JSON.stringify(invoice.raw_extracted_json, null, 2)
            : "Sin datos crudos."}
        </pre>
      </details>
    </div>
  );
}

export function InvoiceDetailModal({ invoiceId, onClose }: { invoiceId: string; onClose: () => void }) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [state, setState] = useState<DetailState>({ kind: "loading" });

  // <dialog> nativo: aporta el foco atrapado, Esc para cerrar y el fondo.
  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  useEffect(() => {
    let cancelled = false;
    getInvoice(invoiceId)
      .then((invoice) => {
        if (!cancelled) setState({ kind: "ready", invoice });
      })
      .catch((error: unknown) => {
        if (!cancelled) setState({ kind: "error", message: errorMessage(error) });
      });
    return () => {
      cancelled = true;
    };
  }, [invoiceId]);

  return (
    <dialog
      ref={dialogRef}
      onClose={onClose}
      onClick={(event) => {
        // Clic en el fondo (fuera del panel) cierra el modal.
        if (event.target === dialogRef.current) dialogRef.current?.close();
      }}
      aria-labelledby="invoice-detail-title"
      className="m-auto w-[min(48rem,calc(100vw-2rem))] max-w-none rounded-xl border border-line bg-surface p-0 text-ink shadow-2xl backdrop:bg-black/70 backdrop:backdrop-blur-sm"
    >
      <div className="flex max-h-[calc(100dvh-4rem)] flex-col">
        <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
          <div className="min-w-0">
            <p className="text-xs text-muted">Detalle de factura</p>
            <h2 id="invoice-detail-title" className="mt-0.5 truncate text-lg font-semibold tracking-tight">
              {state.kind === "ready" ? state.invoice.vendor_name : "Cargando…"}
            </h2>
            {state.kind === "ready" && (
              <div className="mt-2">
                <StatusBadge status={state.invoice.status} isDuplicate={state.invoice.is_duplicate} />
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            aria-label="Cerrar"
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-md border border-line text-muted transition hover:bg-raised hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        <div className="overflow-y-auto px-5 py-5">
          {state.kind === "loading" && (
            <div className="flex justify-center py-12">
              <Loader2 className="size-6 animate-spin text-muted" aria-label="Cargando detalle" />
            </div>
          )}
          {state.kind === "error" && (
            <p role="alert" className="py-8 text-center text-sm">
              No se pudo cargar la factura. {state.message}
            </p>
          )}
          {state.kind === "ready" && <InvoiceBody invoice={state.invoice} />}
        </div>
      </div>
    </dialog>
  );
}
