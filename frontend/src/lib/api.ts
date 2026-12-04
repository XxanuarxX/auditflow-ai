/**
 * Cliente tipado de la API de AuditFlow AI.
 * Los importes llegan como cadenas decimales ("205.00") para no perder precisión.
 */

const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export type InvoiceStatus = "pending" | "processed" | "flagged" | "failed";

export interface InvoiceItem {
  id: string;
  invoice_id: string;
  description: string;
  quantity: string;
  unit_price: string;
  total_price: string;
}

export interface InvoiceSummary {
  id: string;
  vendor_name: string;
  tax_id: string | null;
  invoice_number: string | null;
  total_amount: string;
  currency: string;
  issue_date: string | null;
  status: InvoiceStatus;
  is_duplicate: boolean;
  anomaly_reason: string | null;
  created_at: string;
}

export interface Invoice extends InvoiceSummary {
  user_id: string;
  file_hash: string;
  raw_extracted_json: Record<string, unknown> | null;
  items: InvoiceItem[];
}

export interface InvoiceList {
  items: InvoiceSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface VendorSpend {
  vendor_name: string;
  total_amount: string;
  invoice_count: number;
}

export interface InvoiceStats {
  total_invoiced: string;
  total_invoices: number;
  processed_count: number;
  flagged_count: number;
  duplicate_count: number;
  spend_by_vendor: VendorSpend[];
}

export interface Health {
  status: "ok" | "error";
  database: "connected" | "unavailable";
  environment: string;
  demo_mode: boolean;
}

export interface ListInvoicesParams {
  status?: InvoiceStatus;
  vendorName?: string;
  page?: number;
  pageSize?: number;
}

export class ApiError extends Error {
  constructor(
    message: string,
    /** Código HTTP, o 0 si no hubo respuesta del servidor. */
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function extractDetail(body: unknown): string | null {
  if (typeof body !== "object" || body === null || !("detail" in body)) return null;
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((entry: unknown) =>
        typeof entry === "object" && entry !== null && "msg" in entry
          ? String((entry as { msg: unknown }).msg)
          : null,
      )
      .filter((msg): msg is string => msg !== null);
    return messages.length > 0 ? messages.join(". ") : null;
  }
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { cache: "no-store", ...init });
  } catch {
    throw new ApiError("No se pudo conectar con el servidor.", 0);
  }

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new ApiError(
      extractDetail(body) ?? `El servidor respondió con un error (${response.status}).`,
      response.status,
    );
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Estado del backend. Un 503 (base de datos caída) se devuelve como dato, no como excepción. */
export async function getHealth(signal?: AbortSignal): Promise<Health> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/health`, { cache: "no-store", signal });
  } catch {
    throw new ApiError("No se pudo conectar con el servidor.", 0);
  }
  if (!response.ok && response.status !== 503) {
    throw new ApiError(`El servidor respondió con un error (${response.status}).`, response.status);
  }
  return (await response.json()) as Health;
}

export function uploadInvoice(file: File): Promise<Invoice> {
  const form = new FormData();
  form.append("file", file);
  return request<Invoice>("/api/v1/invoices/upload", { method: "POST", body: form });
}

export function listInvoices(params: ListInvoicesParams = {}): Promise<InvoiceList> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.vendorName?.trim()) query.set("vendor_name", params.vendorName.trim());
  if (params.page) query.set("page", String(params.page));
  if (params.pageSize) query.set("page_size", String(params.pageSize));
  const suffix = query.size > 0 ? `?${query.toString()}` : "";
  return request<InvoiceList>(`/api/v1/invoices${suffix}`);
}

export function getInvoiceStats(): Promise<InvoiceStats> {
  return request<InvoiceStats>("/api/v1/invoices/stats");
}

export function getInvoice(id: string): Promise<Invoice> {
  return request<Invoice>(`/api/v1/invoices/${encodeURIComponent(id)}`);
}

export function deleteInvoice(id: string): Promise<void> {
  return request<void>(`/api/v1/invoices/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Ocurrió un error inesperado.";
}
