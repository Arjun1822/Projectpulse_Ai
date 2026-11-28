import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  Download,
  Loader2,
  Pencil,
  SlidersHorizontal,
  UserPlus,
  Zap,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  assignProjectMemberApi,
  createTaskApi,
  downloadProjectReportCsvApi,
  fetchOrgMembersApi,
  fetchOrgTasksApi,
  fetchProjectApi,
  fetchProjectMembersApi,
  fetchProjectPredictionsApi,
  fetchRecommendationsApi,
  getApiErrorMessage,
  runPredictionApi,
  updateRecommendationApi,
} from "../services/api";
import { Can } from "../components/Can";
import { ErrorState, LoadingState } from "../components/AsyncStates";
import { DriverContributionsBarChart } from "../components/RiskCharts";
import { RiskBadge, StatusBadge } from "../components/StatusBadge";

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { activeOrganizationId, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [selectedUserId, setSelectedUserId] = useState("");
  const [selectedProjRole, setSelectedProjRole] = useState("TEAM_MEMBER");
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const projectQuery = useQuery({
    queryKey: ["project-detail", activeOrganizationId, projectId],
    queryFn: async () => fetchProjectApi(activeOrganizationId!, projectId!),
    enabled: Boolean(activeOrganizationId && projectId),
  });

  const predictionsQuery = useQuery({
    queryKey: ["project-predictions", activeOrganizationId, projectId],
    queryFn: async () => fetchProjectPredictionsApi(activeOrganizationId!, projectId!),
    enabled: Boolean(activeOrganizationId && projectId && hasPermission("risks:read")),
  });

  const tasksQuery = useQuery({
    queryKey: ["project-tasks", activeOrganizationId, projectId],
    queryFn: async () => fetchOrgTasksApi(activeOrganizationId!, { project_id: projectId! }),
    enabled: Boolean(activeOrganizationId && projectId && hasPermission("tasks:read")),
  });

  const recsQuery = useQuery({
    queryKey: ["project-recs", activeOrganizationId, projectId],
    queryFn: async () => fetchRecommendationsApi(activeOrganizationId!, projectId!),
    enabled: Boolean(activeOrganizationId && projectId && hasPermission("risks:read")),
  });

  const membersQuery = useQuery({
    queryKey: ["project-members", activeOrganizationId, projectId],
    queryFn: async () => fetchProjectMembersApi(activeOrganizationId!, projectId!),
    enabled: Boolean(activeOrganizationId && projectId),
  });

  const orgMembersQuery = useQuery({
    queryKey: ["org-members-list", activeOrganizationId],
    queryFn: async () => fetchOrgMembersApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId && hasPermission("users:read")),
  });

  const predictMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId || !projectId) return null;
      return runPredictionApi(activeOrganizationId, projectId);
    },
    onSuccess: (pred) => {
      if (pred) {
        setActionMsg(`Baseline risk score updated: ${pred.risk_score}/100 (${pred.risk_level}).`);
      }
      void queryClient.invalidateQueries({ queryKey: ["project-detail", activeOrganizationId, projectId] });
      void queryClient.invalidateQueries({ queryKey: ["project-predictions", activeOrganizationId, projectId] });
      void queryClient.invalidateQueries({ queryKey: ["project-recs", activeOrganizationId, projectId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
    },
  });

  const addTaskMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId || !projectId || !newTaskTitle.trim()) return null;
      return createTaskApi(activeOrganizationId, projectId, {
        title: newTaskTitle.trim(),
        priority: "MEDIUM",
        story_points: 3,
      });
    },
    onSuccess: () => {
      setNewTaskTitle("");
      void queryClient.invalidateQueries({ queryKey: ["project-tasks", activeOrganizationId, projectId] });
    },
  });

  const assignMemberMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId || !projectId || !selectedUserId) return null;
      return assignProjectMemberApi(activeOrganizationId, projectId, {
        user_id: selectedUserId,
        project_role: selectedProjRole,
      });
    },
    onSuccess: () => {
      setSelectedUserId("");
      void queryClient.invalidateQueries({ queryKey: ["project-members", activeOrganizationId, projectId] });
    },
  });

  const handleExportCsv = async () => {
    if (!activeOrganizationId || !projectId) return;
    const csvText = await downloadProjectReportCsvApi(activeOrganizationId, projectId);
    const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${projectQuery.data?.code || "project"}-risk-report.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (projectQuery.isLoading) return <LoadingState message="Loading project execution detail..." />;
  if (projectQuery.isError) return <ErrorState message={getApiErrorMessage(projectQuery.error)} onRetry={() => void projectQuery.refetch()} />;

  const project = projectQuery.data;
  if (!project) return null;

  const latestPred = predictionsQuery.data?.[0] || null;
  const deviation = Number((project.actual_progress - project.planned_progress).toFixed(1));
  const budgetPct = project.planned_budget > 0 ? Math.round((project.actual_cost_to_date / project.planned_budget) * 100) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <Link to="/projects" className="mt-1 rounded-lg border border-slate-200 p-2 dark:border-slate-700">
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-slate-200 px-2 py-0.5 font-mono text-xs font-semibold dark:bg-slate-800">
                {project.code}
              </span>
              <StatusBadge value={project.status} />
              <RiskBadge level={project.latest_risk_level} score={project.latest_risk_score} />
            </div>
            <h1 className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{project.name}</h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-500 dark:text-slate-400">
              {project.description || "No project description provided."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Can permission="risks:predict">
            <button
              type="button"
              disabled={predictMutation.isPending}
              onClick={() => predictMutation.mutate()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {predictMutation.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Zap className="h-3.5 w-3.5" />}
              Run Baseline Prediction
            </button>
          </Can>
          <Can permission="risks:predict">
            <Link
              to={`/what-if?project=${project.id}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              What-If
            </Link>
          </Can>
          <Can permission="reports:export">
            <button
              type="button"
              onClick={() => void handleExportCsv()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </button>
          </Can>
          <Can permission="projects:update">
            <Link
              to={`/projects/${project.id}/edit`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
            >
              <Pencil className="h-3.5 w-3.5" />
              Edit
            </Link>
          </Can>
        </div>
      </div>

      {actionMsg && (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900">
          {actionMsg}
        </div>
      )}

      {/* Telemetry Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase text-slate-500">Schedule Deviation</p>
          <p className={`mt-2 text-2xl font-bold ${deviation < 0 ? "text-rose-600" : "text-emerald-600"}`}>
            {deviation >= 0 ? `+${deviation}` : deviation} pts
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Actual {project.actual_progress}% vs Plan {project.planned_progress}%
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase text-slate-500">Budget Burn</p>
          <p className="mt-2 text-2xl font-bold">{budgetPct}%</p>
          <p className="mt-1 text-xs text-slate-500">
            ${project.actual_cost_to_date.toLocaleString()} / ${project.planned_budget.toLocaleString()}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase text-slate-500">Task Pressure</p>
          <p className="mt-2 text-2xl font-bold">{project.open_tasks_count} open</p>
          <p className="mt-1 text-xs text-rose-600">{project.overdue_tasks_count} past due date</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase text-slate-500">Scoring Engine</p>
          <p className="mt-2 text-lg font-bold">
            {latestPred ? `${latestPred.risk_score}/100` : "Unscored"}
          </p>
          <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-500">
            <Activity className="h-3 w-3 text-blue-500" />
            {latestPred ? `${latestPred.model_version} (${latestPred.is_ml_model ? "ML" : "Heuristic"})` : "Run prediction"}
          </p>
        </div>
      </div>

      {/* Risk Drivers & Recommendations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Baseline Risk Factor Contributions</h2>
          <p className="mb-3 text-xs text-slate-500">
            Feature telemetry impacts (positive values increase predicted delay probability).
          </p>
          {latestPred && latestPred.risk_drivers.length > 0 ? (
            <>
              <DriverContributionsBarChart drivers={latestPred.risk_drivers} />
              <ul className="mt-4 space-y-2 text-xs">
                {latestPred.risk_drivers.slice(0, 4).map((d) => (
                  <li key={d.feature_name} className="flex items-start justify-between gap-2 rounded-lg bg-slate-50 p-2 dark:bg-slate-800/50">
                    <div>
                      <span className="font-mono font-semibold">{d.feature_name}</span>
                      <p className="text-slate-500 dark:text-slate-400">{d.explanation}</p>
                    </div>
                    <span className={`font-semibold ${d.contribution_score >= 0 ? "text-rose-600" : "text-emerald-600"}`}>
                      {d.contribution_score >= 0 ? `+${d.contribution_score.toFixed(2)}` : d.contribution_score.toFixed(2)}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="py-8 text-center text-sm text-slate-500">No baseline assessment recorded yet.</p>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Mitigation Recommendations</h2>
          <p className="mb-3 text-xs text-slate-500">Auditable remediation actions derived from project signals.</p>
          {(recsQuery.data || []).length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">No open mitigation recommendations.</p>
          ) : (
            <ul className="space-y-3">
              {recsQuery.data!.map((rec) => (
                <li key={rec.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900 dark:text-white">{rec.risk_factor}</span>
                    <StatusBadge value={rec.priority} />
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-300">{rec.suggested_action}</p>
                  <div className="mt-2 flex items-center justify-between">
                    <StatusBadge value={rec.status} />
                    <Can permission="alerts:manage">
                      <button
                        type="button"
                        onClick={async () => {
                          await updateRecommendationApi(
                            activeOrganizationId!,
                            rec.id,
                            rec.status === "OPEN" ? "IN_PROGRESS" : "COMPLETED"
                          );
                          void recsQuery.refetch();
                        }}
                        className="font-semibold text-blue-600 hover:underline"
                      >
                        {rec.status === "OPEN" ? "Start Action" : "Mark Complete"}
                      </button>
                    </Can>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Tasks & Team Members */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold">Project Tasks ({tasksQuery.data?.length || 0})</h2>
            <Link to="/tasks" className="text-xs font-semibold text-blue-600 hover:underline">Manage All →</Link>
          </div>
          <Can permission="tasks:create">
            <div className="mb-3 flex gap-2">
              <input
                type="text"
                value={newTaskTitle}
                onChange={(e) => setNewTaskTitle(e.target.value)}
                placeholder="Quick add task title..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="button"
                disabled={!newTaskTitle.trim() || addTaskMutation.isPending}
                onClick={() => addTaskMutation.mutate()}
                className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-blue-600"
              >
                Add
              </button>
            </div>
          </Can>
          <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
            {(tasksQuery.data || []).slice(0, 6).map((t) => (
              <li key={t.id} className="flex items-center justify-between py-2.5">
                <div>
                  <p className="font-medium text-slate-900 dark:text-white">{t.title}</p>
                  <p className="text-slate-500">
                    {t.story_points} pts · {t.is_overdue ? "OVERDUE" : t.priority}
                  </p>
                </div>
                <StatusBadge value={t.status} />
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-base font-semibold">Project Team Assignment</h2>
          <Can permission="projects:update">
            <div className="mb-4 flex flex-wrap gap-2">
              <select
                aria-label="Select member to assign"
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="">Select org member...</option>
                {(orgMembersQuery.data || []).map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.full_name} ({m.role_name})
                  </option>
                ))}
              </select>
              <select
                value={selectedProjRole}
                onChange={(e) => setSelectedProjRole(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="PROJECT_MANAGER">Project Manager</option>
                <option value="TEAM_MEMBER">Team Member</option>
                <option value="VIEWER">Viewer</option>
              </select>
              <button
                type="button"
                disabled={!selectedUserId}
                onClick={() => assignMemberMutation.mutate()}
                className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
              >
                <UserPlus className="h-3.5 w-3.5" />
                Assign
              </button>
            </div>
          </Can>
          <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
            {(membersQuery.data || []).map((pm) => (
              <li key={pm.id} className="flex items-center justify-between py-2.5">
                <div>
                  <p className="font-medium text-slate-900 dark:text-white">{pm.full_name}</p>
                  <p className="text-slate-500">{pm.email}</p>
                </div>
                <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] dark:bg-slate-800">
                  {pm.project_role}
                </span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
