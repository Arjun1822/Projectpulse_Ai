import { useQuery } from "@tanstack/react-query";
import { Cpu } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { fetchOrgPredictionsApi, fetchProjectsApi, getApiErrorMessage } from "../services/api";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { RiskBadge } from "../components/StatusBadge";

export function PredictionsPage() {
  const { activeOrganizationId } = useAuth();

  const projectsQuery = useQuery({
    queryKey: ["projects-for-preds", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 100 }),
    enabled: Boolean(activeOrganizationId),
  });

  const predsQuery = useQuery({
    queryKey: ["prediction-history", activeOrganizationId],
    queryFn: async () => fetchOrgPredictionsApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  if (predsQuery.isLoading) return <LoadingState message="Loading prediction history..." />;
  if (predsQuery.isError) return <ErrorState message={getApiErrorMessage(predsQuery.error)} onRetry={() => void predsQuery.refetch()} />;

  const projMap = Object.fromEntries((projectsQuery.data?.items || []).map((p) => [p.id, p]));
  const items = predsQuery.data || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Prediction History</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Immutable log of delay risk probability assessments with model lineage and feature explanations.
        </p>
      </div>

      {items.length === 0 ? (
        <EmptyState title="No predictions recorded" description="Run a prediction from a project detail page to log its risk trajectory." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Project</th>
                  <th className="px-4 py-3">Delay Prob.</th>
                  <th className="px-4 py-3">Risk Level</th>
                  <th className="px-4 py-3">Model / Engine</th>
                  <th className="px-4 py-3">Top Driver</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {items.map((p) => {
                  const topDriver = p.risk_drivers[0];
                  return (
                    <tr key={p.id}>
                      <td className="px-4 py-3 text-xs text-slate-500">{new Date(p.created_at).toLocaleString()}</td>
                      <td className="px-4 py-3 font-medium">
                        {projMap[p.project_id]?.name || p.project_id}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{Math.round(p.delay_probability * 100)}%</td>
                      <td className="px-4 py-3"><RiskBadge level={p.risk_level} score={p.risk_score} /></td>
                      <td className="px-4 py-3 text-xs">
                        <span className="inline-flex items-center gap-1 font-mono">
                          <Cpu className="h-3.5 w-3.5 text-slate-400" />
                          {p.model_version}
                        </span>
                        <p className="text-[11px] text-slate-400">
                          {p.is_ml_model ? "Trained ML" : "Baseline Heuristic"} · {p.data_freshness}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300">
                        {topDriver ? `${topDriver.feature_name} (${topDriver.contribution_score.toFixed(2)})` : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
