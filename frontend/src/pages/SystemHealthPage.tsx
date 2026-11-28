import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, Database, RefreshCw, ShieldCheck } from "lucide-react";
import {
  type DatabaseHealthStatus,
  type HealthStatus,
  fetchApiHealth,
  fetchDatabaseHealth,
} from "../services/api";

export function SystemHealthPage() {
  const [apiHealth, setApiHealth] = useState<HealthStatus | null>(null);
  const [dbHealth, setDbHealth] = useState<DatabaseHealthStatus | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const checkSystemHealth = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const [apiRes, dbRes] = await Promise.all([fetchApiHealth(), fetchDatabaseHealth()]);
      setApiHealth(apiRes);
      setDbHealth(dbRes);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Unable to reach ProjectPulse AI backend API.";
      setErrorMessage(message);
      setApiHealth(null);
      setDbHealth(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void checkSystemHealth();
  }, [checkSystemHealth]);

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900 flex items-center justify-center p-6 dark:bg-slate-950 dark:text-slate-100">
      <section className="max-w-xl w-full rounded-2xl border border-slate-200 bg-white shadow-sm p-8 space-y-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 text-navy-900 dark:text-white">
            <Activity className="h-7 w-7 text-blue-600" />
            <h1 className="text-2xl font-bold tracking-tight">ProjectPulse AI</h1>
          </div>
          <button
            type="button"
            onClick={() => void checkSystemHealth()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        <p className="text-slate-600 text-sm dark:text-slate-400">
          Project Delay Risk Predictor &amp; Early Warning System
        </p>

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-2.5 text-sm text-rose-800 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3"
          >
            <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold">Backend Connection Unavailable</p>
              <p className="text-xs text-rose-700 mt-0.5">{errorMessage}</p>
            </div>
          </div>
        )}

        <div className="space-y-3">
          <div className="flex items-center justify-between text-sm rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-950">
            <span className="flex items-center gap-2 font-medium text-slate-700 dark:text-slate-300">
              <ShieldCheck className="h-4 w-4 text-blue-600" />
              FastAPI Service
            </span>
            <span className="text-xs font-semibold text-slate-900 dark:text-white">
              {loading
                ? "Checking..."
                : apiHealth
                  ? `${apiHealth.status.toUpperCase()} (v${apiHealth.version} · ${apiHealth.environment})`
                  : "OFFLINE"}
            </span>
          </div>

          <div className="flex items-center justify-between text-sm rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-950">
            <span className="flex items-center gap-2 font-medium text-slate-700 dark:text-slate-300">
              <Database className="h-4 w-4 text-blue-600" />
              MySQL Database
            </span>
            <span className="text-xs font-semibold text-slate-900 dark:text-white">
              {loading
                ? "Checking..."
                : dbHealth?.connected
                  ? `CONNECTED (${dbHealth.dialect} ${dbHealth.server_version ?? ""})`
                  : dbHealth
                    ? `UNAVAILABLE (${dbHealth.error ?? "check configuration"})`
                    : "UNAVAILABLE"}
            </span>
          </div>
        </div>
      </section>
    </main>
  );
}
