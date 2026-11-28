import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { createSprintApi, fetchOrgSprintsApi, fetchProjectsApi, getApiErrorMessage } from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { StatusBadge } from "../components/StatusBadge";

export function SprintsPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();

  const [projId, setProjId] = useState("");
  const [name, setName] = useState("");
  const [sprintNumber, setSprintNumber] = useState(1);
  const [plannedPoints, setPlannedPoints] = useState(35);
  const [completedPoints, setCompletedPoints] = useState(18);

  const projectsQuery = useQuery({
    queryKey: ["projects-sprints", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 100 }),
    enabled: Boolean(activeOrganizationId),
  });

  const sprintsQuery = useQuery({
    queryKey: ["org-sprints", activeOrganizationId],
    queryFn: async () => fetchOrgSprintsApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const targetProj = projId || projectsQuery.data?.items[0]?.id;
      if (!activeOrganizationId || !targetProj) return null;
      const now = new Date();
      const end = new Date(now.getTime() + 14 * 86400000);
      return createSprintApi(activeOrganizationId, targetProj, {
        name: name.trim(),
        sprint_number: sprintNumber,
        start_date: now.toISOString(),
        end_date: end.toISOString(),
        planned_points: plannedPoints,
        completed_points: completedPoints,
        status: "ACTIVE",
      });
    },
    onSuccess: () => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["org-sprints", activeOrganizationId] });
    },
  });

  const projMap = Object.fromEntries((projectsQuery.data?.items || []).map((p) => [p.id, p]));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Sprint Execution & Velocity</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Monitor story point burn and completion ratios feeding delay risk telemetry.
        </p>
      </div>

      <Can permission="projects:update">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">Add Sprint</h2>
            <div className="grid gap-3 sm:grid-cols-5">
              <select
                value={projId || projectsQuery.data?.items[0]?.id || ""}
                onChange={(e) => setProjId(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                {(projectsQuery.data?.items || []).map((p) => (
                  <option key={p.id} value={p.id}>{p.code} · {p.name}</option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Sprint Name (e.g. Sprint 15)"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="number"
                min={1}
                placeholder="Planned Pts"
                value={plannedPoints}
                onChange={(e) => setPlannedPoints(Number(e.target.value))}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="number"
                min={0}
                placeholder="Completed Pts"
                value={completedPoints}
                onChange={(e) => setCompletedPoints(Number(e.target.value))}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="button"
                disabled={!name.trim() || createMutation.isPending}
                onClick={() => {
                  setSprintNumber((n) => n + 1);
                  createMutation.mutate();
                }}
                className="inline-flex items-center justify-center gap-1 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                <Plus className="h-4 w-4" /> Create Sprint
              </button>
            </div>
          </div>
        </Can>

      {sprintsQuery.isLoading ? (
        <LoadingState message="Loading sprints..." />
      ) : sprintsQuery.isError ? (
        <ErrorState message={getApiErrorMessage(sprintsQuery.error)} onRetry={() => void sprintsQuery.refetch()} />
      ) : (sprintsQuery.data || []).length === 0 ? (
        <EmptyState title="No sprints recorded" description="Create sprints on your projects to track completion velocity." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {sprintsQuery.data!.map((sp) => {
            const pct = sp.planned_points > 0 ? Math.min(100, Math.round((sp.completed_points / sp.planned_points) * 100)) : 0;
            return (
              <div key={sp.id} className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-mono text-slate-500">{projMap[sp.project_id]?.code || "PROJ"}</p>
                    <h3 className="text-base font-semibold">{sp.name}</h3>
                  </div>
                  <StatusBadge value={sp.status} />
                </div>
                <div className="mt-4">
                  <div className="flex justify-between text-xs">
                    <span>Velocity Completion</span>
                    <span className="font-semibold">{sp.completed_points} / {sp.planned_points} pts ({pct}%)</span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                    <div
                      className={`h-full rounded-full ${pct < 60 ? "bg-amber-500" : "bg-emerald-500"}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
                <p className="mt-3 text-xs text-slate-500">
                  {new Date(sp.start_date).toLocaleDateString()} → {new Date(sp.end_date).toLocaleDateString()}
                </p>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
