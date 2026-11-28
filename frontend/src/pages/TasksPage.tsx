import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, Plus, Trash2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  createDependencyApi,
  createTaskApi,
  deleteTaskApi,
  fetchOrgMembersApi,
  fetchOrgTasksApi,
  fetchProjectDependenciesApi,
  fetchProjectsApi,
  getApiErrorMessage,
  updateTaskApi,
} from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { StatusBadge } from "../components/StatusBadge";

export function TasksPage() {
  const { activeOrganizationId, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [projectFilter, setProjectFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [q, setQ] = useState("");
  const [formProjectId, setFormProjectId] = useState("");
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState("HIGH");
  const [storyPoints, setStoryPoints] = useState(5);
  const [assigneeId, setAssigneeId] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [blockingId, setBlockingId] = useState("");
  const [blockedId, setBlockedId] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const projectsQuery = useQuery({
    queryKey: ["projects-all-for-tasks", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 100 }),
    enabled: Boolean(activeOrganizationId),
  });

  const tasksQuery = useQuery({
    queryKey: ["org-tasks", activeOrganizationId, projectFilter, statusFilter, q],
    queryFn: async () =>
      fetchOrgTasksApi(activeOrganizationId!, { project_id: projectFilter, status: statusFilter, q }),
    enabled: Boolean(activeOrganizationId),
  });

  const membersQuery = useQuery({
    queryKey: ["org-members-tasks", activeOrganizationId],
    queryFn: async () => fetchOrgMembersApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId && hasPermission("users:read")),
  });

  const activeDepProjectId = projectFilter || projectsQuery.data?.items[0]?.id || "";
  const depsQuery = useQuery({
    queryKey: ["project-deps", activeOrganizationId, activeDepProjectId],
    queryFn: async () => fetchProjectDependenciesApi(activeOrganizationId!, activeDepProjectId),
    enabled: Boolean(activeOrganizationId && activeDepProjectId),
  });

  const createTaskMutation = useMutation({
    mutationFn: async () => {
      const targetProj = formProjectId || projectFilter || projectsQuery.data?.items[0]?.id;
      if (!activeOrganizationId || !targetProj) return null;
      return createTaskApi(activeOrganizationId, targetProj, {
        title: title.trim(),
        priority,
        story_points: storyPoints,
        assignee_user_id: assigneeId || null,
        due_date: dueDate ? new Date(dueDate).toISOString() : null,
      });
    },
    onSuccess: () => {
      setTitle("");
      setFeedback("Task saved to backend.");
      void queryClient.invalidateQueries({ queryKey: ["org-tasks", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
    },
    onError: (err) => setFeedback(getApiErrorMessage(err)),
  });

  const statusMutation = useMutation({
    mutationFn: async ({ projId, taskId, nextStatus }: { projId: string; taskId: string; nextStatus: string }) => {
      if (!activeOrganizationId) return null;
      return updateTaskApi(activeOrganizationId, projId, taskId, { status: nextStatus });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["org-tasks", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async ({ projId, taskId }: { projId: string; taskId: string }) => {
      if (!activeOrganizationId) return;
      await deleteTaskApi(activeOrganizationId, projId, taskId);
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["org-tasks", activeOrganizationId] }),
  });

  const depMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId || !activeDepProjectId || !blockingId || !blockedId) return null;
      return createDependencyApi(activeOrganizationId, activeDepProjectId, {
        blocking_task_id: blockingId,
        blocked_task_id: blockedId,
      });
    },
    onSuccess: () => {
      setBlockingId("");
      setBlockedId("");
      void queryClient.invalidateQueries({ queryKey: ["project-deps", activeOrganizationId, activeDepProjectId] });
    },
    onError: (err) => setFeedback(getApiErrorMessage(err)),
  });

  const projMap = Object.fromEntries((projectsQuery.data?.items || []).map((p) => [p.id, p]));
  const tasks = tasksQuery.data || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Tasks & Dependencies</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Track execution items, overdue flags, story points, and blocking relationships.
        </p>
      </div>

      {feedback && (
        <div role="status" className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-xs text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
          {feedback}
        </div>
      )}

      <Can permission="tasks:create">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">Create New Task</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
              <select
                value={formProjectId || projectFilter || projectsQuery.data?.items[0]?.id || ""}
                onChange={(e) => setFormProjectId(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                {(projectsQuery.data?.items || []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} · {p.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Task title..."
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm lg:col-span-2 dark:border-slate-700 dark:bg-slate-950"
              />
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="LOW">LOW</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="CRITICAL">CRITICAL</option>
              </select>
              <Can permission="tasks:assign" fallback={
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={storyPoints}
                  onChange={(e) => setStoryPoints(Number(e.target.value))}
                  aria-label="Story points"
                  className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              }>
                <select
                  value={assigneeId}
                  onChange={(e) => setAssigneeId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Unassigned</option>
                  {(membersQuery.data || []).map((m) => (
                    <option key={m.user_id} value={m.user_id}>{m.full_name}</option>
                  ))}
                </select>
              </Can>
              <div className="flex gap-2">
                <input
                  type="date"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <button
                  type="button"
                  disabled={!title.trim() || createTaskMutation.isPending}
                  onClick={() => createTaskMutation.mutate()}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
                >
                  <Plus className="h-3.5 w-3.5" /> Add
                </button>
              </div>
            </div>
          </div>
        </Can>

      {/* Filter Row */}
      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          placeholder="Search tasks..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="min-w-[220px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        />
        <select
          value={projectFilter}
          onChange={(e) => setProjectFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Projects</option>
          {(projectsQuery.data?.items || []).map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Statuses</option>
          <option value="TODO">TODO</option>
          <option value="IN_PROGRESS">IN PROGRESS</option>
          <option value="IN_REVIEW">IN REVIEW</option>
          <option value="BLOCKED">BLOCKED</option>
          <option value="DONE">DONE</option>
        </select>
      </div>

      {tasksQuery.isLoading ? (
        <LoadingState message="Loading tasks..." />
      ) : tasksQuery.isError ? (
        <ErrorState message={getApiErrorMessage(tasksQuery.error)} onRetry={() => void tasksQuery.refetch()} />
      ) : tasks.length === 0 ? (
        <EmptyState title="No tasks matched" description="Create tasks or widen your filters." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-3">Task</th>
                  <th className="px-4 py-3">Project</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Assignee</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {tasks.map((t) => (
                  <tr key={t.id}>
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900 dark:text-white">{t.title}</p>
                      <p className="text-xs text-slate-500">
                        {t.story_points} pts · Reopened {t.reopened_count}x{" "}
                        {t.is_overdue && <span className="ml-1 font-semibold text-rose-600">· OVERDUE</span>}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs font-mono">{projMap[t.project_id]?.code || "PROJ"}</td>
                    <td className="px-4 py-3"><StatusBadge value={t.priority} /></td>
                    <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300">{t.assignee_name || "Unassigned"}</td>
                    <td className="px-4 py-3">
                      <Can permission="tasks:update" fallback={<StatusBadge value={t.status} />}>
                        <select
                          aria-label={`Status for ${t.title}`}
                          value={t.status}
                          onChange={(e) => statusMutation.mutate({ projId: t.project_id, taskId: t.id, nextStatus: e.target.value })}
                          className="rounded border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                        >
                          <option value="TODO">TODO</option>
                          <option value="IN_PROGRESS">IN_PROGRESS</option>
                          <option value="IN_REVIEW">IN_REVIEW</option>
                          <option value="BLOCKED">BLOCKED</option>
                          <option value="DONE">DONE</option>
                        </select>
                      </Can>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Can permission="tasks:delete">
                        <button
                          type="button"
                          aria-label={`Delete ${t.title}`}
                          onClick={() => deleteMutation.mutate({ projId: t.project_id, taskId: t.id })}
                          className="rounded p-1.5 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </Can>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Task Dependency Linker */}
      {activeDepProjectId && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex items-center gap-2">
            <GitBranch className="h-4 w-4 text-blue-600" />
            <h2 className="text-base font-semibold">
              Task Dependencies ({projMap[activeDepProjectId]?.name || "Active Project"})
            </h2>
          </div>
          <Can permission="tasks:update">
            <div className="mb-4 flex flex-wrap gap-2">
                <select
                  value={blockingId}
                  onChange={(e) => setBlockingId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Blocking Task...</option>
                  {tasks.filter((t) => t.project_id === activeDepProjectId).map((t) => (
                    <option key={t.id} value={t.id}>{t.title}</option>
                  ))}
                </select>
                <span className="self-center text-xs font-semibold text-slate-400">blocks →</span>
                <select
                  value={blockedId}
                  onChange={(e) => setBlockedId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Blocked Task...</option>
                  {tasks.filter((t) => t.project_id === activeDepProjectId).map((t) => (
                    <option key={t.id} value={t.id}>{t.title}</option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={!blockingId || !blockedId}
                  onClick={() => depMutation.mutate()}
                  className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40 dark:bg-blue-600"
                >
                  Link Dependency
                </button>
              </div>
            </Can>
          <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
            {(depsQuery.data || []).length === 0 ? (
              <li className="text-slate-400">No dependency edges linked for this project.</li>
            ) : (
              depsQuery.data!.map((d) => {
                const blocker = tasks.find((t) => t.id === d.blocking_task_id)?.title || d.blocking_task_id;
                const blocked = tasks.find((t) => t.id === d.blocked_task_id)?.title || d.blocked_task_id;
                return (
                  <li key={d.id} className="rounded bg-slate-50 px-3 py-2 dark:bg-slate-800/50">
                    <span className="font-semibold">{blocker}</span> → blocks →{" "}
                    <span className="font-semibold text-rose-600 dark:text-rose-400">{blocked}</span>
                  </li>
                );
              })
            )}
          </ul>
        </section>
      )}
    </div>
  );
}
