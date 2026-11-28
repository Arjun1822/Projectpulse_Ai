import { useQuery } from "@tanstack/react-query";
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

  if (predsQuery.isLoading) return <LoadingState message="Loading risk assessments..." />;
  if (predsQuery.isError) return <ErrorState message={getApiErrorMessage(predsQuery.error)} onRetry={() => void predsQuery.refetch()} />;

  const projMap = Object.fromEntries((projectsQuery.data?.items || []).map((p) => [p.id, p]));
  const items = predsQuery.data || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Prediction History</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Historical record of project delay risk assessments and primary risk drivers.
        </p>
      </div>

      {items.length === 0 ? (
        <EmptyState title="No assessments recorded" description="Run a risk assessment from a project detail page to log its history." />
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
                      <td className="px-4 py-3 text-xs capitalize text-slate-600 dark:text-slate-300">
                        {topDriver ? `${topDriver.feature_name.replace(/_/g, " ")} (${topDriver.contribution_score.toFixed(2)})` : "—"}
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
