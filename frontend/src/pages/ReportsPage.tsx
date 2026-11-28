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

  return (
    <div className="space-y-6">
      <div className="no-print flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Executive Risk Reports & Exports</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Inspect auditable project risk summaries and export CSV/JSON/Print artifacts.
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
        <LoadingState message="Compiling project risk summary..." />
      ) : reportQuery.isError ? (
        <ErrorState message={getApiErrorMessage(reportQuery.error)} onRetry={() => void reportQuery.refetch()} />
      ) : reportQuery.data ? (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="border-b border-slate-200 pb-4 dark:border-slate-800">
            <p className="text-xs uppercase tracking-wider text-slate-500">ProjectPulse AI Formal Summary</p>
            <h2 className="mt-1 text-xl font-bold">{(reportQuery.data.project as { name?: string })?.name}</h2>
            <p className="text-xs text-slate-500">Generated: {String(reportQuery.data.generated_at)}</p>
          </div>
          <pre className="max-h-[480px] overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-100">
            {JSON.stringify(reportQuery.data, null, 2)}
          </pre>
        </div>
      ) : null}
    </div>
  );
}
