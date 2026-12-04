"use client";

import { BarChart3 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { VendorSpend } from "@/lib/api";
import { formatCompactMoney, formatMoney, formatNumber } from "@/lib/format";

const MAX_BARS = 7;
const ROW_HEIGHT = 36;
const ACCENT = "#338ced";
const MUTED = "#8f97a8";
const LINE = "#232936";

interface VendorDatum {
  name: string;
  total: number;
  invoices: number;
}

/** Los proveedores que no caben se agrupan en "Otros" en vez de recortarse. */
function toChartData(vendors: readonly VendorSpend[]): VendorDatum[] {
  const data = vendors.map((vendor) => ({
    name: vendor.vendor_name,
    total: Number(vendor.total_amount),
    invoices: vendor.invoice_count,
  }));
  if (data.length <= MAX_BARS) return data;

  const visible = data.slice(0, MAX_BARS - 1);
  const rest = data.slice(MAX_BARS - 1);
  return [
    ...visible,
    {
      name: `Otros (${rest.length})`,
      total: rest.reduce((sum, vendor) => sum + vendor.total, 0),
      invoices: rest.reduce((sum, vendor) => sum + vendor.invoices, 0),
    },
  ];
}

function truncate(label: string, max = 20): string {
  return label.length > max ? `${label.slice(0, max - 1)}…` : label;
}

interface VendorTickProps {
  x?: number | string;
  y?: number | string;
  payload?: { value?: string };
}

/** Etiqueta en una sola línea: el tick por defecto parte los nombres largos en varias. */
function VendorTick({ x, y, payload }: VendorTickProps) {
  return (
    <text x={x} y={y} dy={4} textAnchor="end" fill={MUTED} fontSize={12}>
      {truncate(payload?.value ?? "")}
    </text>
  );
}

interface ChartTooltipProps {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: VendorDatum }>;
}

function ChartTooltip({ active, payload }: ChartTooltipProps) {
  const datum = payload?.[0]?.payload;
  if (!active || !datum) return null;
  return (
    <div className="rounded-lg border border-line bg-raised px-3 py-2 text-xs shadow-xl">
      <p className="font-medium text-ink">{datum.name}</p>
      <p className="mt-1 tabular-nums text-ink">{formatMoney(datum.total)}</p>
      <p className="text-muted">
        {formatNumber(datum.invoices)} {datum.invoices === 1 ? "factura" : "facturas"}
      </p>
    </div>
  );
}

export function VendorChart({ vendors }: { vendors: readonly VendorSpend[] | null }) {
  const data = vendors ? toChartData(vendors) : [];

  return (
    <section className="flex flex-col rounded-xl border border-line bg-surface p-5">
      <h2 className="text-sm font-semibold">Gasto por proveedor</h2>
      <p className="mt-0.5 text-xs text-muted">Importe total facturado, sin contar duplicados.</p>

      {vendors === null ? (
        <div className="mt-4 min-h-44 flex-1 animate-pulse rounded-lg bg-raised" />
      ) : data.length === 0 ? (
        <div className="mt-4 flex min-h-44 flex-1 flex-col items-center justify-center rounded-lg border border-dashed border-line text-center">
          <BarChart3 className="size-7 text-muted" aria-hidden="true" />
          <p className="mt-2 text-sm text-muted">Sube una factura para ver el gasto por proveedor.</p>
        </div>
      ) : (
        <>
          <div className="mt-4" style={{ height: data.length * ROW_HEIGHT + 40 }} aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 0 }}>
                <CartesianGrid horizontal={false} stroke={LINE} />
                <XAxis
                  type="number"
                  tickFormatter={(value: number) => formatCompactMoney(value)}
                  tick={{ fill: MUTED, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={150}
                  tick={<VendorTick />}
                  axisLine={{ stroke: LINE }}
                  tickLine={false}
                />
                <Tooltip content={<ChartTooltip />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
                <Bar dataKey="total" fill={ACCENT} radius={[0, 4, 4, 0]} barSize={14} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Los mismos datos como tabla para lectores de pantalla. */}
          <table className="sr-only">
            <caption>Gasto por proveedor</caption>
            <thead>
              <tr>
                <th scope="col">Proveedor</th>
                <th scope="col">Importe</th>
                <th scope="col">Facturas</th>
              </tr>
            </thead>
            <tbody>
              {data.map((vendor) => (
                <tr key={vendor.name}>
                  <th scope="row">{vendor.name}</th>
                  <td>{formatMoney(vendor.total)}</td>
                  <td>{vendor.invoices}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
