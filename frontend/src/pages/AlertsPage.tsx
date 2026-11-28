import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Eye } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { fetchAlertsApi, getApiErrorMessage, updateAlertApi } from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { StatusBadge } from "../components/StatusBadge";

export function AlertsPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");

  const alertsQuery = useQuery({
    queryKey: ["alerts-page", activeOrganizationId, statusFilter, severityFilter],
    queryFn: async () => fetchAlertsApi(activeOrganizationId!, { status: statusFilter, severity: severityFilter }),
    enabled: Boolean(activeOrganizationId),
  });

  const updateMutation = useMutation({
    mutationFn: async ({ id, status }: { id: string; status: string }) => {
      if (!activeOrganizationId) return null;
      return updateAlertApi(activeOrganizationId, id, { status });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["alerts-page", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["nav-alerts", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Early Warning Alerts</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Deduplicated rule-based and baseline risk warnings across monitored projects.
          </p>
        </div>
        <div className="flex gap-2">
          <select
            aria-label="Filter alert status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Statuses</option>
            <option value="OPEN">OPEN</option>
            <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
            <option value="RESOLVED">RESOLVED</option>
          </select>
          <select
            aria-label="Filter alert severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
          </select>
        </div>
      </div>

      {alertsQuery.isLoading ? (
        <LoadingState message="Loading early warnings..." />
      ) : alertsQuery.isError ? (
        <ErrorState message={getApiErrorMessage(alertsQuery.error)} onRetry={() => void alertsQuery.refetch()} />
      ) : (alertsQuery.data || []).length === 0 ? (
        <EmptyState title="No alerts matched filters" description="All filtered risk thresholds are currently clear." />
      ) : (
        <div className="space-y-3">
          {alertsQuery.data!.map((a) => (
            <div
              key={a.id}
              className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge value={a.severity} />
                  <StatusBadge value={a.status} />
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] dark:bg-slate-800">
                    {a.rule_code}
                  </span>
                </div>
                <h3 className="text-base font-semibold text-slate-900 dark:text-white">{a.title}</h3>
                <p className="text-sm text-slate-600 dark:text-slate-300">{a.description}</p>
                <p className="text-xs text-slate-400">
                  Project: {a.project_name || a.project_id} · Created {new Date(a.created_at).toLocaleString()}
                </p>
              </div>
              <Can permission="alerts:manage">
                <div className="flex shrink-0 gap-2">
                  {a.status === "OPEN" && (
                    <button
                      type="button"
                      onClick={() => updateMutation.mutate({ id: a.id, status: "ACKNOWLEDGED" })}
                      className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                    >
                      <Eye className="h-3.5 w-3.5" /> Acknowledge
                    </button>
                  )}
                  {a.status !== "RESOLVED" && (
                    <button
                      type="button"
                      onClick={() => updateMutation.mutate({ id: a.id, status: "RESOLVED" })}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Resolve
                    </button>
                  )}
                </div>
              </Can>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
