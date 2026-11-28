import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Info, Zap } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  fetchOrgPredictionsApi,
  fetchProjectsApi,
  getApiErrorMessage,
  runPredictionApi,
} from "../services/api";
import { Can } from "../components/Can";
import { ErrorState, LoadingState } from "../components/AsyncStates";
import { DriverContributionsBarChart, RiskDistributionBarChart } from "../components/RiskCharts";
import { RiskBadge } from "../components/StatusBadge";

export function RiskAnalyticsPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();
  const [selectedProjId, setSelectedProjId] = useState<string>("");

  const projectsQuery = useQuery({
    queryKey: ["risk-projects", activeOrganizationId],
    queryFn: async () =>
      fetchProjectsApi(activeOrganizationId!, { sort_by: "risk_score", sort_order: "desc", page_size: 50 }),
    enabled: Boolean(activeOrganizationId),
  });

  const predsQuery = useQuery({
    queryKey: ["org-predictions", activeOrganizationId],
    queryFn: async () => fetchOrgPredictionsApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  const runMutation = useMutation({
    mutationFn: async (projectId: string) => {
      if (!activeOrganizationId) return null;
      return runPredictionApi(activeOrganizationId, projectId);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["risk-projects", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["org-predictions", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
    },
  });

  if (projectsQuery.isLoading || predsQuery.isLoading) {
    return <LoadingState message="Analyzing delay risk telemetry across projects..." />;
  }
  if (projectsQuery.isError) {
    return <ErrorState message={getApiErrorMessage(projectsQuery.error)} onRetry={() => void projectsQuery.refetch()} />;
  }

  const projects = projectsQuery.data?.items || [];
  const activeProj = projects.find((p) => p.id === selectedProjId) || projects[0] || null;
  const activePred = predsQuery.data?.find((pr) => pr.project_id === activeProj?.id) || null;

  const counts: Record<string, number> = { LOW: 0, MEDIUM: 0, HIGH: 0, CRITICAL: 0 };
  for (const p of projects) {
    const lvl = p.latest_risk_level || "LOW";
    counts[lvl] = (counts[lvl] || 0) + 1;
  }
  const distData = Object.entries(counts).map(([level, count]) => ({ level, count }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Risk Analytics & Explainability</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Transparent breakdown of schedule slippage drivers across the portfolio.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
          <Info className="h-4 w-4 shrink-0" />
          <span>Active Scorer: <code>baseline-heuristic-0.1.0</code> (Deterministic telemetry baseline; ML training runs in Phase 5)</span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-base font-semibold">Portfolio Risk Distribution</h2>
          <RiskDistributionBarChart data={distData} />
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold">Driver Breakdown by Project</h2>
            <div className="flex items-center gap-2">
              <select
                aria-label="Inspect project drivers"
                value={activeProj?.id || ""}
                onChange={(e) => setSelectedProjId(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.code} · {p.name}</option>
                ))}
              </select>
              {activeProj && (
                <Can permission="risks:predict">
                  <button
                    type="button"
                    disabled={runMutation.isPending}
                    onClick={() => runMutation.mutate(activeProj.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    <Zap className="h-3.5 w-3.5" /> Re-score
                  </button>
                </Can>
              )}
            </div>
          </div>
          {activePred ? (
            <DriverContributionsBarChart drivers={activePred.risk_drivers} />
          ) : (
            <p className="py-12 text-center text-sm text-slate-500">Select a scored project to inspect feature contributions.</p>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 text-base font-semibold">Portfolio Delay Risk Leaderboard</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="pb-2.5">Project</th>
                <th className="pb-2.5">Progress Gap</th>
                <th className="pb-2.5">Overdue Tasks</th>
                <th className="pb-2.5">Prior Slip Rate</th>
                <th className="pb-2.5">Risk Tier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {projects.map((p) => (
                <tr key={p.id}>
                  <td className="py-3 font-medium">{p.code} · {p.name}</td>
                  <td className="py-3 text-xs">{(p.actual_progress - p.planned_progress).toFixed(1)} pts</td>
                  <td className="py-3 text-xs">{p.overdue_tasks_count}</td>
                  <td className="py-3 text-xs">{Math.round(p.previous_release_slip_rate * 100)}%</td>
                  <td className="py-3"><RiskBadge level={p.latest_risk_level} score={p.latest_risk_score} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
