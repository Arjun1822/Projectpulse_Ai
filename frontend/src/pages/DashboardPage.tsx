import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUpRight,
  CalendarClock,
  CheckCircle2,
  Clock3,
  FolderKanban,
  Gauge,
  Plus,
  RefreshCw,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  fetchDashboardSummaryApi,
  getApiErrorMessage,
  updateAlertApi,
} from "../services/api";
import { Can } from "../components/Can";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";
import { HealthTrendLineChart, RiskDistributionBarChart } from "../components/RiskCharts";
import { RiskBadge, StatusBadge } from "../components/StatusBadge";

export function DashboardPage() {
  const { activeOrganizationId, activeOrganization } = useAuth();
  const queryClient = useQueryClient();

  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary", activeOrganizationId],
    queryFn: async () => {
      if (!activeOrganizationId) throw new Error("No active organization selected.");
      return fetchDashboardSummaryApi(activeOrganizationId);
    },
    enabled: Boolean(activeOrganizationId),
  });

  const ackMutation = useMutation({
    mutationFn: async (alertId: string) => {
      if (!activeOrganizationId) return null;
      return updateAlertApi(activeOrganizationId, alertId, { status: "ACKNOWLEDGED" });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
      void queryClient.invalidateQueries({ queryKey: ["nav-alerts", activeOrganizationId] });
    },
  });

  if (summaryQuery.isLoading) {
    return <LoadingState message="Loading portfolio telemetry and delay risk signals..." />;
  }

  if (summaryQuery.isError) {
    return (
      <ErrorState
        message={getApiErrorMessage(summaryQuery.error)}
        onRetry={() => void summaryQuery.refetch()}
      />
    );
  }

  const data = summaryQuery.data;
  if (!data) return null;

  const kpis = [
    { label: "Total Projects", value: data.total_projects, sub: `${data.active_projects} active`, icon: FolderKanban, tone: "text-blue-600 bg-blue-50 dark:bg-blue-950/50 dark:text-blue-400" },
    { label: "On-Time Trajectory", value: data.on_time_projects, sub: `${data.delayed_projects} delayed / at-risk`, icon: CheckCircle2, tone: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50 dark:text-emerald-400" },
    { label: "High / Critical Risk", value: data.high_risk_projects + data.critical_risk_projects, sub: `${data.critical_risk_projects} critical`, icon: AlertTriangle, tone: "text-rose-600 bg-rose-50 dark:bg-rose-950/50 dark:text-rose-400" },
    { label: "Avg Risk Score", value: `${data.average_risk_score}`, sub: `${data.overdue_tasks} overdue tasks`, icon: Gauge, tone: "text-amber-600 bg-amber-50 dark:bg-amber-950/50 dark:text-amber-400" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Portfolio Executive Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {activeOrganization?.name} · Real-time telemetry & baseline heuristic delay risk overview
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void summaryQuery.refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
          <Can permission="projects:create">
            <Link
              to="/projects/new"
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              New Project
            </Link>
          </Can>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {card.label}
                </p>
                <div className={`rounded-lg p-2 ${card.tone}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-3xl font-bold text-slate-900 dark:text-white">{card.value}</p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{card.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold">Risk Level Distribution</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">Projects grouped by baseline delay risk tier</p>
            </div>
            <Link to="/risk-analytics" className="text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400">
              Deep Dive →
            </Link>
          </div>
          <RiskDistributionBarChart data={data.risk_distribution} />
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold">Portfolio Risk Trend</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">Daily average risk score from recorded assessments</p>
            </div>
            <Link to="/predictions" className="text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400">
              Predictions →
            </Link>
          </div>
          <HealthTrendLineChart data={data.health_trends} />
        </section>
      </div>

      {data.total_projects === 0 ? (
        <EmptyState
          title="No projects in this workspace yet"
          description="Create your first software project to track tasks, sprints, capacity, and generate baseline delivery risk assessments."
          action={
            <Can permission="projects:create">
              <Link
                to="/projects/new"
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                <Plus className="h-4 w-4" />
                Create First Project
              </Link>
            </Can>
          }
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Portfolio Status Table */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold">Portfolio Health & Progress</h2>
              <Link to="/projects" className="text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400">
                All Projects →
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                    <th className="pb-2.5">Project</th>
                    <th className="pb-2.5">Progress</th>
                    <th className="pb-2.5">Overdue</th>
                    <th className="pb-2.5">Risk</th>
                    <th className="pb-2.5 text-right">Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.portfolio.map((proj) => (
                    <tr key={proj.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="py-3 pr-3">
                        <p className="font-semibold text-slate-900 dark:text-white">{proj.name}</p>
                        <p className="text-xs text-slate-500">{proj.code} · {proj.methodology.replace(/_/g, " ")}</p>
                      </td>
                      <td className="py-3 pr-3">
                        <div className="flex items-center gap-2 text-xs">
                          <span className="font-semibold">{Math.round(proj.actual_progress)}%</span>
                          <span className="text-slate-400">/ {Math.round(proj.planned_progress)}% plan</span>
                        </div>
                        <div className="mt-1 h-1.5 w-28 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                          <div
                            className="h-full rounded-full bg-blue-600"
                            style={{ width: `${Math.min(100, Math.max(0, proj.actual_progress))}%` }}
                          />
                        </div>
                      </td>
                      <td className="py-3 pr-3 text-xs">
                        <span className={proj.overdue_tasks_count > 0 ? "font-semibold text-rose-600" : "text-slate-500"}>
                          {proj.overdue_tasks_count} overdue
                        </span>
                      </td>
                      <td className="py-3 pr-3">
                        <RiskBadge level={proj.latest_risk_level} score={proj.latest_risk_score} />
                      </td>
                      <td className="py-3 text-right">
                        <Link
                          to={`/projects/${proj.id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
                        >
                          Open <ArrowUpRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Recent Alerts & Deadlines */}
          <div className="space-y-6">
            <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold">Recent Early Warnings</h2>
                <Link to="/alerts" className="text-xs font-semibold text-blue-600 hover:underline">
                  All ({data.active_alerts})
                </Link>
              </div>
              {data.recent_alerts.length === 0 ? (
                <p className="text-xs text-slate-500">No open alerts detected.</p>
              ) : (
                <ul className="space-y-3">
                  {data.recent_alerts.slice(0, 4).map((alert) => (
                    <li key={alert.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-white">{alert.title}</span>
                        <StatusBadge value={alert.severity} />
                      </div>
                      <p className="mt-1 text-slate-500 dark:text-slate-400">{alert.project_name}</p>
                      <div className="mt-2 flex items-center justify-between">
                        <StatusBadge value={alert.status} />
                        {alert.status === "OPEN" && (
                          <Can permission="alerts:manage">
                            <button
                              type="button"
                              onClick={() => ackMutation.mutate(alert.id)}
                              className="font-semibold text-blue-600 hover:underline dark:text-blue-400"
                            >
                              Acknowledge
                            </button>
                          </Can>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex items-center gap-2">
                <CalendarClock className="h-4 w-4 text-slate-500" />
                <h2 className="text-base font-semibold">Upcoming Deadlines</h2>
              </div>
              <ul className="space-y-2.5">
                {data.upcoming_deadlines.slice(0, 4).map((p) => (
                  <li key={p.id} className="flex items-center justify-between text-xs">
                    <Link to={`/projects/${p.id}`} className="truncate font-medium text-slate-800 hover:underline dark:text-slate-200">
                      {p.name}
                    </Link>
                    <span className="inline-flex shrink-0 items-center gap-1 text-slate-500">
                      <Clock3 className="h-3 w-3" />
                      {new Date(p.planned_end_date).toLocaleDateString()}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
