import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, Printer } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  downloadProjectReportCsvApi,
  fetchProjectReportJsonApi,
  fetchProjectsApi,
  getApiErrorMessage,
} from "../services/api";
import { Can } from "../components/Can";
import { ErrorState, LoadingState } from "../components/AsyncStates";
import { RiskBadge, StatusBadge } from "../components/StatusBadge";

interface ReportProjectInfo {
  code?: string;
  name?: string;
  status?: string;
  methodology?: string;
  planned_end_date?: string;
  planned_progress?: number;
  actual_progress?: number;
  planned_budget?: number;
  actual_cost_to_date?: number;
}

interface ReportPredictionInfo {
  risk_score?: number;
  risk_level?: string;
  delay_probability?: number;
}

interface ReportAlertInfo {
  id: string;
  title: string;
  severity: string;
  status: string;
  description: string;
}

interface ReportRecInfo {
  id: string;
  risk_factor: string;
  priority: string;
  status: string;
  suggested_action: string;
}

export function ReportsPage() {
  const { activeOrganizationId } = useAuth();
  const [selectedProjId, setSelectedProjId] = useState("");

  const projectsQuery = useQuery({
    queryKey: ["projects-reports", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 100 }),
    enabled: Boolean(activeOrganizationId),
  });

  const targetProjId = selectedProjId || projectsQuery.data?.items[0]?.id || "";

  const reportQuery = useQuery({
    queryKey: ["project-report-json", activeOrganizationId, targetProjId],
    queryFn: async () => fetchProjectReportJsonApi(activeOrganizationId!, targetProjId),
    enabled: Boolean(activeOrganizationId && targetProjId),
  });

  const handleDownloadCsv = async () => {
    if (!activeOrganizationId || !targetProjId) return;
    const csvData = await downloadProjectReportCsvApi(activeOrganizationId, targetProjId);
    const blob = new Blob([csvData], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `projectpulse-report-${targetProjId}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadJson = () => {
    if (!reportQuery.data) return;
    const blob = new Blob([JSON.stringify(reportQuery.data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `projectpulse-report-${targetProjId}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const report = reportQuery.data;
  const project = (report?.project as ReportProjectInfo | undefined) || {};
  const organization = (report?.organization as { name?: string } | undefined) || {};
  const latestPred = (report?.latest_prediction as ReportPredictionInfo | null | undefined) || null;
  const alerts = (report?.alerts as ReportAlertInfo[] | undefined) || [];
  const recs = (report?.recommendations as ReportRecInfo[] | undefined) || [];
  const openAlertsCount = typeof report?.open_alerts_count === "number" ? report.open_alerts_count : 0;

  return (
    <div className="space-y-6">
      <div className="no-print flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Risk Reports</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Review project risk summaries and export reports to CSV, JSON, or print.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Select project report"
            value={targetProjId}
            onChange={(e) => setSelectedProjId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            {(projectsQuery.data?.items || []).map((p) => (
              <option key={p.id} value={p.id}>{p.code} · {p.name}</option>
            ))}
          </select>
          <Can permission="reports:export">
            <button
              type="button"
              onClick={() => void handleDownloadCsv()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" /> Export CSV
            </button>
            <button
              type="button"
              onClick={handleDownloadJson}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
            >
              <Download className="h-3.5 w-3.5" /> JSON
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
            >
              <Printer className="h-3.5 w-3.5" /> Print / PDF
            </button>
          </Can>
        </div>
      </div>

      {reportQuery.isLoading ? (
        <LoadingState message="Compiling project report..." />
      ) : reportQuery.isError ? (
        <ErrorState message={getApiErrorMessage(reportQuery.error)} onRetry={() => void reportQuery.refetch()} />
      ) : report ? (
        <div className="space-y-6 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800">
            <div>
              <p className="text-xs uppercase tracking-wider text-slate-500">
                {organization.name || "Workspace"} · Project Risk Summary
              </p>
              <h2 className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                {project.code ? `${project.code} · ` : ""}{project.name || "Project"}
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Generated {new Date(String(report.generated_at)).toLocaleString()}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {project.status && <StatusBadge value={project.status} />}
              {latestPred && <RiskBadge level={latestPred.risk_level} score={latestPred.risk_score} />}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs font-semibold uppercase text-slate-500">Progress</p>
              <p className="mt-1 text-xl font-bold">{Math.round(project.actual_progress ?? 0)}%</p>
              <p className="text-xs text-slate-500">Planned {Math.round(project.planned_progress ?? 0)}%</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs font-semibold uppercase text-slate-500">Budget Spent</p>
              <p className="mt-1 text-xl font-bold">
                ${Number(project.actual_cost_to_date ?? 0).toLocaleString()}
              </p>
              <p className="text-xs text-slate-500">
                of ${Number(project.planned_budget ?? 0).toLocaleString()} planned
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs font-semibold uppercase text-slate-500">Open Alerts</p>
              <p className="mt-1 text-xl font-bold">{openAlertsCount}</p>
              <p className="text-xs text-slate-500">{alerts.length} total recorded</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs font-semibold uppercase text-slate-500">Target Delivery</p>
              <p className="mt-1 text-xl font-bold">
                {project.planned_end_date ? new Date(project.planned_end_date).toLocaleDateString() : "—"}
              </p>
              <p className="text-xs capitalize text-slate-500">
                {(project.methodology || "").replace(/_/g, " ") || "Standard"}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <h3 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">
                Alerts ({alerts.length})
              </h3>
              {alerts.length === 0 ? (
                <p className="text-xs text-slate-500">No alerts recorded for this project.</p>
              ) : (
                <ul className="space-y-2.5">
                  {alerts.map((a) => (
                    <li key={a.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-white">{a.title}</span>
                        <div className="flex gap-1.5">
                          <StatusBadge value={a.severity} />
                          <StatusBadge value={a.status} />
                        </div>
                      </div>
                      <p className="mt-1 text-slate-500 dark:text-slate-400">{a.description}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">
                Recommendations ({recs.length})
              </h3>
              {recs.length === 0 ? (
                <p className="text-xs text-slate-500">No recommendations recorded for this project.</p>
              ) : (
                <ul className="space-y-2.5">
                  {recs.map((r) => (
                    <li key={r.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-white">{r.risk_factor}</span>
                        <div className="flex gap-1.5">
                          <StatusBadge value={r.priority} />
                          <StatusBadge value={r.status} />
                        </div>
                      </div>
                      <p className="mt-1 text-slate-500 dark:text-slate-400">{r.suggested_action}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
