import { AlertTriangle, CheckCircle2, Clock, Copy, XCircle, type LucideIcon } from "lucide-react";

import type { InvoiceStatus } from "@/lib/api";

interface BadgeStyle {
  label: string;
  icon: LucideIcon;
  iconClass: string;
  borderClass: string;
}

function resolveStyle(status: InvoiceStatus, isDuplicate: boolean): BadgeStyle {
  if (isDuplicate) {
    return { label: "Duplicada", icon: Copy, iconClass: "text-warning", borderClass: "border-warning/40 bg-warning/10" };
  }
  switch (status) {
    case "processed":
      return { label: "Procesada", icon: CheckCircle2, iconClass: "text-good", borderClass: "border-good/40 bg-good/10" };
    case "flagged":
      return { label: "Con alerta", icon: AlertTriangle, iconClass: "text-critical", borderClass: "border-critical/50 bg-critical/10" };
    case "failed":
      return { label: "Fallida", icon: XCircle, iconClass: "text-critical", borderClass: "border-critical/50 bg-critical/10" };
    case "pending":
      return { label: "Pendiente", icon: Clock, iconClass: "text-muted", borderClass: "border-line bg-raised" };
  }
}

export function StatusBadge({ status, isDuplicate }: { status: InvoiceStatus; isDuplicate: boolean }) {
  const { label, icon: Icon, iconClass, borderClass } = resolveStyle(status, isDuplicate);
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-medium text-ink ${borderClass}`}
    >
      <Icon className={`size-3.5 ${iconClass}`} aria-hidden="true" />
      {label}
    </span>
  );
}
