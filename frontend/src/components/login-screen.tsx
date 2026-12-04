"use client";

import { AlertTriangle, Loader2, ScanSearch, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useState, type FormEvent } from "react";

import { errorMessage, getToken, login, loginDemo, register } from "@/lib/api";

type Mode = "login" | "register";
type Pending = Mode | "demo" | null;

const TABS: ReadonlyArray<{ mode: Mode; label: string }> = [
  { mode: "login", label: "Iniciar sesión" },
  { mode: "register", label: "Registrarse" },
];

const INPUT =
  "mt-1.5 w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm placeholder:text-muted focus:border-accent focus:outline-none disabled:opacity-60";

export function LoginScreen() {
  const router = useRouter();
  const formId = useId();
  const [mode, setMode] = useState<Mode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState<Pending>(null);
  const [error, setError] = useState<string | null>(null);

  // Con sesión abierta no tiene sentido mostrar el acceso.
  useEffect(() => {
    if (getToken()) router.replace("/");
  }, [router]);

  const busy = pending !== null;

  async function run(kind: Exclude<Pending, null>, action: () => Promise<unknown>) {
    setPending(kind);
    setError(null);
    try {
      await action();
      router.replace("/");
    } catch (cause) {
      setError(errorMessage(cause));
      setPending(null);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run(mode, () =>
      mode === "login"
        ? login(email, password)
        : register({ email, password, full_name: fullName }),
    );
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="flex size-11 items-center justify-center rounded-xl bg-accent/15 text-accent ring-1 ring-accent/30">
            <ScanSearch className="size-6" aria-hidden="true" />
          </span>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight">
            AuditFlow <span className="text-accent">AI</span>
          </h1>
          <p className="mt-1 text-sm text-muted">Auditoría y extracción financiera de facturas</p>
        </div>

        <div className="rounded-xl border border-line bg-surface p-6">
          <button
            type="button"
            onClick={() => void run("demo", loginDemo)}
            disabled={busy}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-canvas transition hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-60"
          >
            {pending === "demo" ? (
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="size-4" aria-hidden="true" />
            )}
            Probar Modo Demo (1 clic)
          </button>
          <p className="mt-2 text-center text-xs text-muted">
            Sin registro. Entra a una cuenta compartida con facturas de ejemplo.
          </p>

          <div className="my-5 flex items-center gap-3 text-xs text-muted">
            <span className="h-px flex-1 bg-line" />
            o usa tu cuenta
            <span className="h-px flex-1 bg-line" />
          </div>

          <div role="tablist" aria-label="Tipo de acceso" className="flex rounded-lg border border-line bg-canvas p-0.5">
            {TABS.map((tab) => (
              <button
                key={tab.mode}
                type="button"
                role="tab"
                id={`${formId}-tab-${tab.mode}`}
                aria-selected={mode === tab.mode}
                aria-controls={`${formId}-panel`}
                disabled={busy}
                onClick={() => {
                  setMode(tab.mode);
                  setError(null);
                }}
                className={`flex-1 rounded-md px-3 py-1.5 text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
                  mode === tab.mode ? "bg-raised text-ink shadow-sm" : "text-muted hover:text-ink"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <form
            id={`${formId}-panel`}
            role="tabpanel"
            aria-labelledby={`${formId}-tab-${mode}`}
            onSubmit={handleSubmit}
            className="mt-5 space-y-4"
          >
            {mode === "register" && (
              <label className="block text-sm font-medium">
                Nombre completo
                <input
                  type="text"
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                  autoComplete="name"
                  required
                  maxLength={255}
                  disabled={busy}
                  className={INPUT}
                />
              </label>
            )}

            <label className="block text-sm font-medium">
              Correo electrónico
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                autoComplete="email"
                required
                disabled={busy}
                placeholder="tu@empresa.com"
                className={INPUT}
              />
            </label>

            <label className="block text-sm font-medium">
              Contraseña
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                minLength={mode === "register" ? 8 : undefined}
                disabled={busy}
                className={INPUT}
              />
              {mode === "register" && (
                <span className="mt-1.5 block text-xs font-normal text-muted">Mínimo 8 caracteres.</span>
              )}
            </label>

            {error && (
              <div role="alert" className="flex items-start gap-2.5 rounded-lg border border-critical/50 bg-critical/10 px-3 py-2.5 text-sm">
                <AlertTriangle className="mt-0.5 size-4 shrink-0 text-critical" aria-hidden="true" />
                <p>{error}</p>
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-line bg-raised px-4 py-2.5 text-sm font-semibold transition hover:border-accent/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-60"
            >
              {(pending === "login" || pending === "register") && (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              )}
              {mode === "login" ? "Iniciar sesión" : "Crear cuenta"}
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
