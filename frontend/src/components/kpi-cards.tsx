import { BadgeCheck, CircleDollarSign, FileCheck2, ShieldAlert, type LucideIcon } from "lucide-react";

import type { InvoiceStats } from "@/lib/api";
import { formatMoney, formatNumber, formatPercent } from "@/lib/format";

interface Kpi {
  label: string;
  value: string;
  detail: string;
  icon: LucideIcon;
}

function buildKpis(stats: InvoiceStats): Kpi[] {
  const approvalRate = stats.total_invoices > 0 ? stats.processed_count / stats.total_invoices : null;
  return [
    {
      label: "Total auditado",
      value: formatMoney(stats.total_invoiced),
      detail: `${formatNumber(stats.total_invoices)} facturas · sin duplicados`,
      icon: CircleDollarSign,
    },
    {
      label: "Facturas procesadas",
      value: formatNumber(stats.processed_count),
      detail: "Sin anomalías detectadas",
      icon: FileCheck2,
    },
    {
      label: "Alertas / duplicados",
      value: formatNumber(stats.flagged_count),
      detail: `${formatNumber(stats.duplicate_count)} duplicadas`,
      icon: ShieldAlert,
    },
    {
      label: "Tasa de aprobación",
      value: approvalRate === null ? "—" : formatPercent(approvalRate),
      detail: "Procesadas sobre el total",
      icon: BadgeCheck,
    },
  ];
}

const PLACEHOLDER_LABELS = ["Total auditado", "Facturas procesadas", "Alertas / duplicados", "Tasa de aprobación"];

export function KpiCards({ stats }: { stats: InvoiceStats | null }) {
  if (stats === null) {
    return (
      <section aria-label="Indicadores" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {PLACEHOLDER_LABELS.map((label) => (
          <div key={label} className="rounded-xl border border-line bg-surface p-5">
            <p className="text-sm text-muted">{label}</p>
            <div className="mt-3 h-8 w-32 animate-pulse rounded bg-raised" />
            <div className="mt-3 h-3 w-40 animate-pulse rounded bg-raised" />
          </div>
        ))}
      </section>
    );
  }

  return (
    <section aria-label="Indicadores" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {buildKpis(stats).map(({ label, value, detail, icon: Icon }) => (
        <div key={label} className="rounded-xl border border-line bg-surface p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-sm text-muted">{label}</p>
            <Icon className="size-4 text-muted" aria-hidden="true" />
          </div>
          <p className="mt-2 text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
          <p className="mt-1.5 text-xs text-muted">{detail}</p>
        </div>
      ))}
    </section>
  );
}
