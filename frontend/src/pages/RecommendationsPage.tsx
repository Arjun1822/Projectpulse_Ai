import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Play, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  fetchProjectsApi,
  fetchRecommendationsApi,
  getApiErrorMessage,
  updateRecommendationApi,
} from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { StatusBadge } from "../components/StatusBadge";

export function RecommendationsPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();

  const projectsQuery = useQuery({
    queryKey: ["projects-recs", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 100 }),
    enabled: Boolean(activeOrganizationId),
  });

  const recsQuery = useQuery({
    queryKey: ["org-recommendations", activeOrganizationId],
    queryFn: async () => fetchRecommendationsApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  const mutateStatus = useMutation({
    mutationFn: async ({ id, status }: { id: string; status: string }) => {
      if (!activeOrganizationId) return null;
      return updateRecommendationApi(activeOrganizationId, id, status);
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["org-recommendations", activeOrganizationId] }),
  });

  if (recsQuery.isLoading) return <LoadingState message="Loading mitigation recommendations..." />;
  if (recsQuery.isError) return <ErrorState message={getApiErrorMessage(recsQuery.error)} onRetry={() => void recsQuery.refetch()} />;

  const projMap = Object.fromEntries((projectsQuery.data?.items || []).map((p) => [p.id, p]));
  const items = recsQuery.data || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Mitigation Recommendations</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Actionable remediation steps prioritized by schedule risk factor contribution.
        </p>
      </div>

      {items.length === 0 ? (
        <EmptyState title="No recommendations yet" description="Run risk assessments on active projects to generate targeted mitigation steps." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((r) => (
            <div key={r.id} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono text-slate-500">{projMap[r.project_id]?.code || "PROJECT"}</span>
                  <div className="flex gap-1.5">
                    <StatusBadge value={r.priority} />
                    <StatusBadge value={r.status} />
                  </div>
                </div>
                <h3 className="mt-2 text-base font-semibold text-slate-900 dark:text-white">{r.risk_factor}</h3>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{r.explanation}</p>
                <p className="mt-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-800 dark:bg-slate-800/60 dark:text-slate-200">
                  {r.suggested_action}
                </p>
              </div>
              <Can permission="alerts:manage">
                <div className="mt-4 flex flex-wrap gap-2">
                  {r.status === "OPEN" && (
                    <button
                      type="button"
                      onClick={() => mutateStatus.mutate({ id: r.id, status: "IN_PROGRESS" })}
                      className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      <Play className="h-3 w-3" /> Start Action
                    </button>
                  )}
                  {r.status !== "COMPLETED" && (
                    <button
                      type="button"
                      onClick={() => mutateStatus.mutate({ id: r.id, status: "COMPLETED" })}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      <Check className="h-3 w-3" /> Complete
                    </button>
                  )}
                  {r.status !== "DISMISSED" && (
                    <button
                      type="button"
                      onClick={() => mutateStatus.mutate({ id: r.id, status: "DISMISSED" })}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold dark:border-slate-700"
                    >
                      <X className="h-3 w-3" /> Dismiss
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
