import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowUpRight, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { deleteProjectApi, fetchProjectsApi, getApiErrorMessage } from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { RiskBadge, StatusBadge } from "../components/StatusBadge";

export function ProjectsPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();

  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const projectsQuery = useQuery({
    queryKey: ["projects", activeOrganizationId, q, statusFilter, riskFilter, sortBy, sortOrder, page],
    queryFn: async () => {
      if (!activeOrganizationId) throw new Error("No active organization.");
      return fetchProjectsApi(activeOrganizationId, {
        q,
        status: statusFilter,
        risk_level: riskFilter,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: 20,
      });
    },
    enabled: Boolean(activeOrganizationId),
  });

  const deleteMutation = useMutation({
    mutationFn: async (projectId: string) => {
      if (!activeOrganizationId) return;
      await deleteProjectApi(activeOrganizationId, projectId);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["projects", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Projects</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Search, filter, and monitor release delivery trajectories.
          </p>
        </div>
        <Can permission="projects:create">
          <Link
            to="/projects/new"
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            Create Project
          </Link>
        </Can>
      </div>

      {/* Filters Bar */}
      <div className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="search"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
            placeholder="Search by code, title, description..."
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">All Statuses</option>
          <option value="IN_PROGRESS">In Progress</option>
          <option value="AT_RISK">At Risk</option>
          <option value="DELAYED">Delayed</option>
          <option value="COMPLETED">Completed</option>
        </select>
        <select
          aria-label="Filter by risk level"
          value={riskFilter}
          onChange={(e) => {
            setRiskFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">All Risk Levels</option>
          <option value="LOW">Low</option>
          <option value="MEDIUM">Medium</option>
          <option value="HIGH">High</option>
          <option value="CRITICAL">Critical</option>
        </select>
        <select
          aria-label="Sort projects"
          value={`${sortBy}:${sortOrder}`}
          onChange={(e) => {
            const [sb, so] = e.target.value.split(":");
            setSortBy(sb);
            setSortOrder(so);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="created_at:desc">Newest First</option>
          <option value="risk_score:desc">Highest Risk First</option>
          <option value="planned_end_date:asc">Nearest Deadline</option>
          <option value="name:asc">Name (A-Z)</option>
        </select>
      </div>

      {projectsQuery.isLoading ? (
        <LoadingState message="Fetching organization projects..." />
      ) : projectsQuery.isError ? (
        <ErrorState message={getApiErrorMessage(projectsQuery.error)} onRetry={() => void projectsQuery.refetch()} />
      ) : (projectsQuery.data?.items.length || 0) === 0 ? (
        <EmptyState
          title="No matching projects found"
          description="Adjust your search or filters, or create a new software project to track."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-3">Project</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Progress vs Plan</th>
                  <th className="px-4 py-3">Deadline</th>
                  <th className="px-4 py-3">Baseline Risk</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {projectsQuery.data!.items.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3.5">
                      <Link to={`/projects/${p.id}`} className="font-semibold text-slate-900 hover:text-blue-600 dark:text-white">
                        {p.name}
                      </Link>
                      <p className="text-xs text-slate-500">
                        {p.code} · {p.open_tasks_count} open ({p.overdue_tasks_count} overdue)
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge value={p.status} />
                    </td>
                    <td className="px-4 py-3.5 text-xs">
                      <span className="font-semibold">{Math.round(p.actual_progress)}%</span>
                      <span className="text-slate-400"> / {Math.round(p.planned_progress)}%</span>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600 dark:text-slate-300">
                      {new Date(p.planned_end_date).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3.5">
                      <RiskBadge level={p.latest_risk_level} score={p.latest_risk_score} />
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center justify-end gap-2">
                        <Link
                          to={`/projects/${p.id}`}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          View <ArrowUpRight className="h-3 w-3" />
                        </Link>
                        <Can permission="projects:update">
                          <Link
                            to={`/projects/${p.id}/edit`}
                            aria-label={`Edit ${p.name}`}
                            className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Link>
                        </Can>
                        <Can permission="projects:delete">
                          <button
                            type="button"
                            aria-label={`Delete ${p.name}`}
                            onClick={() => deleteMutation.mutate(p.id)}
                            className="rounded-md border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:hover:bg-rose-950/40"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </Can>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {projectsQuery.data!.total > 20 && (
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs dark:border-slate-800">
              <span>
                Page {page} · {projectsQuery.data!.total} projects
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded border px-2.5 py-1 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page * 20 >= projectsQuery.data!.total}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded border px-2.5 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
