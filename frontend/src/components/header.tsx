import { Download, LogOut, ScanSearch, UserRound } from "lucide-react";

export type ServerState =
  | { kind: "checking" }
  | { kind: "online"; demoMode: boolean }
  | { kind: "degraded" }
  | { kind: "offline" };

const SERVER_LABELS: Record<ServerState["kind"], { text: string; dotClass: string }> = {
  checking: { text: "Conectando…", dotClass: "bg-muted animate-pulse" },
  online: { text: "Servidor en línea", dotClass: "bg-good" },
  degraded: { text: "Base de datos no disponible", dotClass: "bg-warning" },
  offline: { text: "Servidor sin conexión", dotClass: "bg-critical" },
};

interface HeaderProps {
  server: ServerState;
  /** Nombre del usuario; null mientras se carga el perfil. */
  userName: string | null;
  exportCount: number;
  onExport: () => void;
  onLogout: () => void;
}

export function Header({ server, userName, exportCount, onExport, onLogout }: HeaderProps) {
  const { text, dotClass } = SERVER_LABELS[server.kind];

  return (
    <header className="sticky top-0 z-20 border-b border-line bg-canvas/85 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <span className="flex size-9 items-center justify-center rounded-lg bg-accent/15 text-accent ring-1 ring-accent/30">
            <ScanSearch className="size-5" aria-hidden="true" />
          </span>
          <div className="leading-tight">
            <p className="text-base font-semibold tracking-tight">
              AuditFlow <span className="text-accent">AI</span>
            </p>
            <p className="text-xs text-muted">Auditoría y extracción financiera</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            role="status"
            className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-medium"
          >
            <span className={`size-2 rounded-full ${dotClass}`} aria-hidden="true" />
            {text}
            {server.kind === "online" && server.demoMode && (
              <span className="rounded bg-raised px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-muted">
                Demo
              </span>
            )}
          </span>

          <button
            type="button"
            onClick={onExport}
            disabled={exportCount === 0}
            title={exportCount === 0 ? "No hay facturas visibles para exportar" : undefined}
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm font-medium transition hover:border-accent/60 hover:bg-raised focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-line disabled:hover:bg-surface"
          >
            <Download className="size-4" aria-hidden="true" />
            Exportar CSV
          </button>

          <div className="flex items-center gap-2 border-l border-line pl-2">
            {userName && (
              <span className="flex max-w-40 items-center gap-1.5 text-sm" title={userName}>
                <UserRound className="size-4 shrink-0 text-muted" aria-hidden="true" />
                <span className="truncate">{userName}</span>
              </span>
            )}
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm font-medium transition hover:border-accent/60 hover:bg-raised focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              <LogOut className="size-4" aria-hidden="true" />
              Cerrar sesión
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
