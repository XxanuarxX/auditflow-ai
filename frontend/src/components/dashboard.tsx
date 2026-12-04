"use client";

import { AlertTriangle, Loader2, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Dropzone } from "@/components/dropzone";
import { Header, type ServerState } from "@/components/header";
import { InvoiceDetailModal } from "@/components/invoice-detail-modal";
import { InvoiceTable, type StatusFilter } from "@/components/invoice-table";
import { KpiCards } from "@/components/kpi-cards";
import { VendorChart } from "@/components/vendor-chart";
import {
  deleteInvoice,
  errorMessage,
  getCurrentUser,
  getHealth,
  getInvoiceStats,
  getToken,
  listInvoices,
  logout,
  onUnauthorized,
  type InvoiceList,
  type InvoiceStats,
  type User,
} from "@/lib/api";
import { downloadCsv, invoicesToCsv } from "@/lib/csv";

const PAGE_SIZE = 10;
const HEALTH_INTERVAL_MS = 15_000;
const SEARCH_DEBOUNCE_MS = 300;

function useDebounced<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

/** Exige sesión: sin token redirige a /login y no monta el panel ni pide datos. */
export function Dashboard() {
  const router = useRouter();
  const [hasSession, setHasSession] = useState(false);
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setHasSession(true);

    let cancelled = false;
    getCurrentUser()
      .then((current) => {
        if (!cancelled) setUser(current);
      })
      .catch(() => {
        // Un 401 lo gestiona onUnauthorized; si el servidor no responde,
        // el panel se muestra igualmente y el badge indica el estado.
      });

    const unsubscribe = onUnauthorized(() => router.replace("/login"));
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [router]);

  if (!hasSession) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Loader2 className="size-6 animate-spin text-muted" aria-label="Cargando" />
      </div>
    );
  }

  return (
    <DashboardContent
      user={user}
      onLogout={() => {
        logout();
        router.replace("/login");
      }}
    />
  );
}

function DashboardContent({ user, onLogout }: { user: User | null; onLogout: () => void }) {
  const [server, setServer] = useState<ServerState>({ kind: "checking" });
  const [stats, setStats] = useState<InvoiceStats | null>(null);
  const [list, setList] = useState<InvoiceList | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounced(search, SEARCH_DEBOUNCE_MS);
  const [page, setPage] = useState(1);

  const [refreshKey, setRefreshKey] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);

  // Estado del servidor: sondeo periódico; al recuperarse se recargan los datos.
  const wasReachable = useRef(true);
  useEffect(() => {
    let cancelled = false;

    async function check() {
      let next: ServerState;
      try {
        const health = await getHealth();
        next = health.status === "ok" ? { kind: "online", demoMode: health.demo_mode } : { kind: "degraded" };
      } catch {
        next = { kind: "offline" };
      }
      if (cancelled) return;
      setServer(next);
      const reachable = next.kind === "online";
      if (reachable && !wasReachable.current) refresh();
      wasReachable.current = reachable;
    }

    void check();
    const timer = window.setInterval(() => void check(), HEALTH_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [refresh]);

  useEffect(() => {
    let cancelled = false;
    getInvoiceStats()
      .then((data) => {
        if (!cancelled) setStats(data);
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(errorMessage(cause));
      });
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  useEffect(() => {
    let cancelled = false;
    setListLoading(true);
    listInvoices({
      status: statusFilter === "all" ? undefined : statusFilter,
      vendorName: debouncedSearch,
      page,
      pageSize: PAGE_SIZE,
    })
      .then((data) => {
        if (cancelled) return;
        // Tras borrar la última fila de una página, se retrocede a la anterior.
        if (data.items.length === 0 && data.total > 0 && page > 1) {
          setPage(Math.max(1, Math.ceil(data.total / PAGE_SIZE)));
          return;
        }
        setList(data);
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(errorMessage(cause));
      })
      .finally(() => {
        if (!cancelled) setListLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter, debouncedSearch, page, refreshKey]);

  async function handleDelete(id: string) {
    setDeletingId(id);
    try {
      await deleteInvoice(id);
      if (selectedId === id) setSelectedId(null);
      refresh();
    } catch (cause) {
      setError(`No se pudo eliminar la factura. ${errorMessage(cause)}`);
    } finally {
      setDeletingId(null);
    }
  }

  function handleExport() {
    if (!list || list.items.length === 0) return;
    const today = new Date().toISOString().slice(0, 10);
    downloadCsv(`auditflow-facturas-${today}.csv`, invoicesToCsv(list.items));
  }

  return (
    <div className="min-h-screen">
      <Header
        server={server}
        userName={user?.full_name ?? null}
        exportCount={list?.items.length ?? 0}
        onExport={handleExport}
        onLogout={onLogout}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
        {error && (
          <div role="alert" className="flex items-start gap-3 rounded-lg border border-critical/50 bg-critical/10 px-4 py-3 text-sm">
            <AlertTriangle className="mt-0.5 size-4 shrink-0 text-critical" aria-hidden="true" />
            <p className="flex-1">{error}</p>
            <button
              type="button"
              onClick={() => setError(null)}
              aria-label="Cerrar aviso"
              className="rounded text-muted transition hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          </div>
        )}

        <KpiCards stats={stats} />

        <div className="grid gap-6 lg:grid-cols-5">
          <div className="grid lg:col-span-2">
            <Dropzone onUploaded={refresh} />
          </div>
          <div className="grid lg:col-span-3">
            <VendorChart vendors={stats?.spend_by_vendor ?? null} />
          </div>
        </div>

        <InvoiceTable
          list={list}
          loading={listLoading}
          statusFilter={statusFilter}
          search={search}
          deletingId={deletingId}
          onStatusFilterChange={(filter) => {
            setStatusFilter(filter);
            setPage(1);
          }}
          onSearchChange={(value) => {
            setSearch(value);
            setPage(1);
          }}
          onPageChange={setPage}
          onOpen={setSelectedId}
          onDelete={(id) => void handleDelete(id)}
        />
      </main>

      {selectedId && (
        <InvoiceDetailModal key={selectedId} invoiceId={selectedId} onClose={() => setSelectedId(null)} />
      )}
    </div>
  );
}
