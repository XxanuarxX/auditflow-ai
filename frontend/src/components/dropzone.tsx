"use client";

import { AlertTriangle, CheckCircle2, FileUp, Loader2, XCircle } from "lucide-react";
import { useId, useRef, useState, type DragEvent } from "react";

import { errorMessage, uploadInvoice } from "@/lib/api";

const ACCEPTED_TYPES = ["application/pdf", "image/png", "image/jpeg"];
const MAX_BYTES = 10 * 1024 * 1024;

type Outcome = "ok" | "flagged" | "error";

interface UploadResult {
  key: string;
  filename: string;
  outcome: Outcome;
  message: string;
}

interface Progress {
  current: number;
  total: number;
  filename: string;
}

const OUTCOME_ICONS: Record<Outcome, { icon: typeof CheckCircle2; className: string }> = {
  ok: { icon: CheckCircle2, className: "text-good" },
  flagged: { icon: AlertTriangle, className: "text-warning" },
  error: { icon: XCircle, className: "text-critical" },
};

function validate(file: File): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) return "Tipo no soportado. Usa PDF, PNG o JPG.";
  if (file.size > MAX_BYTES) return "Supera el tamaño máximo de 10 MB.";
  if (file.size === 0) return "El archivo está vacío.";
  return null;
}

export function Dropzone({ onUploaded }: { onUploaded: () => void }) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [results, setResults] = useState<UploadResult[]>([]);

  const busy = progress !== null;

  async function handleFiles(files: File[]) {
    if (files.length === 0 || busy) return;
    const batch: UploadResult[] = [];
    let uploadedAny = false;

    for (const [index, file] of files.entries()) {
      const key = `${Date.now()}-${index}`;
      const problem = validate(file);
      if (problem) {
        batch.push({ key, filename: file.name, outcome: "error", message: problem });
        continue;
      }

      setProgress({ current: index + 1, total: files.length, filename: file.name });
      try {
        const invoice = await uploadInvoice(file);
        uploadedAny = true;
        batch.push(
          invoice.status === "flagged"
            ? {
                key,
                filename: file.name,
                outcome: "flagged",
                message: invoice.anomaly_reason ?? "Marcada para revisión.",
              }
            : { key, filename: file.name, outcome: "ok", message: "Procesada sin anomalías." },
        );
      } catch (error) {
        batch.push({ key, filename: file.name, outcome: "error", message: errorMessage(error) });
      }
    }

    setProgress(null);
    setResults(batch);
    if (inputRef.current) inputRef.current.value = "";
    if (uploadedAny) onUploaded();
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    void handleFiles(Array.from(event.dataTransfer.files));
  }

  return (
    <section className="flex flex-col rounded-xl border border-line bg-surface p-5">
      <h2 className="text-sm font-semibold">Subir facturas</h2>
      <p className="mt-0.5 text-xs text-muted">La IA extrae los datos y la auditoría se ejecuta al instante.</p>

      <label
        htmlFor={inputId}
        onDragOver={(event) => {
          event.preventDefault();
          if (!busy) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        aria-busy={busy}
        className={`mt-4 flex min-h-44 flex-1 flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-6 text-center transition focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent ${
          busy
            ? "cursor-progress border-accent/50 bg-accent/5"
            : dragging
              ? "cursor-copy border-accent bg-accent/10"
              : "cursor-pointer border-line hover:border-accent/60 hover:bg-raised/60"
        }`}
      >
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          multiple
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          disabled={busy}
          onChange={(event) => void handleFiles(Array.from(event.target.files ?? []))}
          className="sr-only"
        />

        {progress ? (
          <div role="status" className="flex w-full flex-col items-center">
            <Loader2 className="size-8 animate-spin text-accent" aria-hidden="true" />
            <p className="mt-3 text-sm font-medium">
              Analizando {progress.current} de {progress.total}…
            </p>
            <p className="mt-1 max-w-full truncate text-xs text-muted">{progress.filename}</p>
            <div className="mt-4 h-1 w-40 overflow-hidden rounded-full bg-raised">
              <div className="h-full w-1/2 animate-pulse rounded-full bg-accent" />
            </div>
          </div>
        ) : (
          <>
            <FileUp className={`size-8 ${dragging ? "text-accent" : "text-muted"}`} aria-hidden="true" />
            <p className="mt-3 text-sm font-medium">
              {dragging ? "Suelta los archivos aquí" : "Arrastra tus facturas o haz clic para elegirlas"}
            </p>
            <p className="mt-1 text-xs text-muted">PDF, PNG o JPG · máximo 10 MB por archivo</p>
          </>
        )}
      </label>

      {results.length > 0 && (
        <ul aria-live="polite" className="mt-4 space-y-2">
          {results.map(({ key, filename, outcome, message }) => {
            const { icon: Icon, className } = OUTCOME_ICONS[outcome];
            return (
              <li key={key} className="flex gap-2.5 rounded-lg border border-line bg-raised/60 px-3 py-2 text-xs">
                <Icon className={`mt-0.5 size-4 shrink-0 ${className}`} aria-hidden="true" />
                <div className="min-w-0">
                  <p className="truncate font-medium">{filename}</p>
                  <p className="mt-0.5 text-muted">{message}</p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
