import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { createResourceApi, fetchOrgResourcesApi, fetchProjectsApi, getApiErrorMessage } from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";

export function ResourcesPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();

  const [projId, setProjId] = useState("");
  const [memberName, setMemberName] = useState("");
  const [roleTitle, setRoleTitle] = useState("Senior Software Engineer");
  const [capacity, setCapacity] = useState(40);
  const [allocated, setAllocated] = useState(44);

  const projectsQuery = useQuery({
    queryKey: ["projects-res", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 100 }),
    enabled: Boolean(activeOrganizationId),
  });

  const resourcesQuery = useQuery({
    queryKey: ["org-resources", activeOrganizationId],
    queryFn: async () => fetchOrgResourcesApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const targetProj = projId || projectsQuery.data?.items[0]?.id;
      if (!activeOrganizationId || !targetProj) return null;
      return createResourceApi(activeOrganizationId, targetProj, {
        member_name: memberName.trim(),
        role_title: roleTitle.trim(),
        weekly_capacity_hours: capacity,
        allocated_hours: allocated,
      });
    },
    onSuccess: () => {
      setMemberName("");
      void queryClient.invalidateQueries({ queryKey: ["org-resources", activeOrganizationId] });
    },
  });

  const projMap = Object.fromEntries((projectsQuery.data?.items || []).map((p) => [p.id, p]));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Resource Capacity Management</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Monitor team workload and identify over-allocated contributors (&gt;100% capacity).
        </p>
      </div>

      <Can permission="projects:update">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">Allocate Resource Capacity</h2>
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
                placeholder="Engineer Name"
                value={memberName}
                onChange={(e) => setMemberName(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="text"
                placeholder="Role Title"
                value={roleTitle}
                onChange={(e) => setRoleTitle(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <div className="flex gap-2">
                <input
                  type="number"
                  min={1}
                  title="Capacity Hrs/wk"
                  value={capacity}
                  onChange={(e) => setCapacity(Number(e.target.value))}
                  className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="number"
                  min={0}
                  title="Allocated Hrs/wk"
                  value={allocated}
                  onChange={(e) => setAllocated(Number(e.target.value))}
                  className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <button
                type="button"
                disabled={!memberName.trim() || createMutation.isPending}
                onClick={() => createMutation.mutate()}
                className="inline-flex items-center justify-center gap-1 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                <Plus className="h-4 w-4" /> Allocate
              </button>
            </div>
          </div>
        </Can>

      {resourcesQuery.isLoading ? (
        <LoadingState message="Loading team allocations..." />
      ) : resourcesQuery.isError ? (
        <ErrorState message={getApiErrorMessage(resourcesQuery.error)} onRetry={() => void resourcesQuery.refetch()} />
      ) : (resourcesQuery.data || []).length === 0 ? (
        <EmptyState title="No resource records found" description="Add contributor capacity allocations to track team utilization across projects." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
              <tr>
                <th className="px-4 py-3">Contributor</th>
                <th className="px-4 py-3">Project</th>
                <th className="px-4 py-3">Hours (Alloc / Cap)</th>
                <th className="px-4 py-3">Utilization</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {resourcesQuery.data!.map((r) => {
                const overloaded = r.utilization_pct > 100;
                return (
                  <tr key={r.id}>
                    <td className="px-4 py-3">
                      <p className="font-semibold">{r.member_name}</p>
                      <p className="text-xs text-slate-500">{r.role_title}</p>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">{projMap[r.project_id]?.code || "PROJ"}</td>
                    <td className="px-4 py-3 text-xs">{r.allocated_hours}h / {r.weekly_capacity_hours}h</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="h-2 w-28 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                          <div
                            className={`h-full rounded-full ${overloaded ? "bg-rose-500" : "bg-emerald-500"}`}
                            style={{ width: `${Math.min(100, r.utilization_pct)}%` }}
                          />
                        </div>
                        <span className={`text-xs font-bold ${overloaded ? "text-rose-600" : "text-emerald-600"}`}>
                          {r.utilization_pct}% {overloaded ? "(Overloaded)" : ""}
                        </span>
                      </div>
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
