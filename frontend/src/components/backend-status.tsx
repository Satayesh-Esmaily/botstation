"use client";

import { useEffect, useState } from "react";

import { getHealth, getReadiness, type HealthResponse } from "@/lib/health";

type DatabaseState = "ok" | "error" | "unknown";

type Status =
  | { state: "checking" }
  | { state: "online"; health: HealthResponse; database: DatabaseState; checkedAt: Date }
  | { state: "offline"; message: string; checkedAt: Date };

const CHECK_INTERVAL_MS = 10_000;

function useBackendHealth() {
  const [status, setStatus] = useState<Status>({ state: "checking" });
  const [manualChecks, setManualChecks] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function check() {
      try {
        const [health, readiness] = await Promise.all([
          getHealth(controller.signal),
          // An API that has no readiness endpoint yet is shown as "unknown", not as a failure.
          getReadiness(controller.signal).catch((error) => {
            if (controller.signal.aborted) throw error;
            return null;
          }),
        ]);
        const database: DatabaseState = readiness?.checks.database ?? "unknown";
        setStatus({ state: "online", health, database, checkedAt: new Date() });
      } catch (error) {
        if (controller.signal.aborted) return;
        const message = error instanceof Error ? error.message : "Unknown error";
        setStatus({ state: "offline", message, checkedAt: new Date() });
      }
    }

    void check();
    const timer = setInterval(check, CHECK_INTERVAL_MS);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
    // Pressing "Check again" changes manualChecks, which restarts this effect.
  }, [manualChecks]);

  return { status, checkAgain: () => setManualChecks((n) => n + 1) };
}

export function BackendStatus() {
  const { status, checkAgain } = useBackendHealth();

  const databaseDown = status.state === "online" && status.database === "error";
  const dot =
    status.state === "online" && !databaseDown
      ? "bg-emerald-500"
      : status.state === "offline"
        ? "bg-red-500"
        : "bg-amber-500";

  const label =
    status.state === "online"
      ? "API online"
      : status.state === "offline"
        ? "API offline"
        : "Checking the API...";

  return (
    <section
      aria-label="Backend status"
      className="w-full max-w-sm rounded-2xl border border-foreground/15 p-5 text-left"
    >
      <div role="status" className="flex items-center gap-2.5">
        <span className={`h-2.5 w-2.5 rounded-full ${dot}`} aria-hidden="true" />
        <span className="font-medium">{label}</span>
      </div>

      {status.state === "online" && (
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-foreground/60">Service</dt>
          <dd>{status.health.app}</dd>
          <dt className="text-foreground/60">Version</dt>
          <dd>{status.health.version}</dd>
          <dt className="text-foreground/60">Environment</dt>
          <dd>{status.health.environment}</dd>
          <dt className="text-foreground/60">Database</dt>
          <dd
            className={
              status.database === "ok"
                ? "text-emerald-600 dark:text-emerald-400"
                : status.database === "error"
                  ? "text-red-600 dark:text-red-400"
                  : "text-foreground/60"
            }
          >
            {status.database === "ok"
              ? "Connected"
              : status.database === "error"
                ? "Unreachable"
                : "Unknown"}
          </dd>
        </dl>
      )}

      {status.state === "offline" && (
        <p className="mt-3 text-sm text-foreground/70">
          {status.message}. Make sure the backend is running on port 8000.
        </p>
      )}

      <div className="mt-4 flex items-center justify-between text-xs text-foreground/60">
        <span>
          {status.state === "checking"
            ? "Waiting for the first answer"
            : `Last check: ${status.checkedAt.toLocaleTimeString()}`}
        </span>
        <button
          type="button"
          onClick={checkAgain}
          className="rounded-md border border-foreground/15 px-2.5 py-1 text-foreground/80 hover:bg-foreground/5"
        >
          Check again
        </button>
      </div>
    </section>
  );
}