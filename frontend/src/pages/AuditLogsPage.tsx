import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../context/AuthContext";
import { fetchAuditLogsApi, getApiErrorMessage } from "../services/api";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncStates";

export function AuditLogsPage() {
  const { activeOrganizationId } = useAuth();
  const [actionFilter, setActionFilter] = useState("");
  const [page, setPage] = useState(1);

  const logsQuery = useQuery({
    queryKey: ["audit-logs", activeOrganizationId, actionFilter, page],
    queryFn: async () =>
      fetchAuditLogsApi(activeOrganizationId!, { action: actionFilter || undefined, page, page_size: 25 }),
    enabled: Boolean(activeOrganizationId),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Security & Compliance Audit Logs</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Immutable organization trail of authentication, RBAC changes, predictions, and report exports.
          </p>
        </div>
        <input
          type="search"
          placeholder="Filter by action (e.g. member, risk, project)..."
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            setPage(1);
          }}
          className="min-w-[260px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        />
      </div>

      {logsQuery.isLoading ? (
        <LoadingState message="Loading audit log entries..." />
      ) : logsQuery.isError ? (
        <ErrorState message={getApiErrorMessage(logsQuery.error)} onRetry={() => void logsQuery.refetch()} />
      ) : (logsQuery.data?.items.length || 0) === 0 ? (
        <EmptyState title="No audit events matched" description="No recorded events match your filter." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {logsQuery.data!.items.map((log) => (
                  <tr key={log.id}>
                    <td className="px-4 py-3 text-slate-500">{new Date(log.created_at).toLocaleString()}</td>
                    <td className="px-4 py-3 font-medium">{log.actor_email || log.actor_user_id || "system"}</td>
                    <td className="px-4 py-3 font-mono font-semibold text-blue-600 dark:text-blue-400">{log.action}</td>
                    <td className="px-4 py-3">{log.resource_type}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                      {JSON.stringify(log.details_json)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {logsQuery.data!.total > 25 && (
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs dark:border-slate-800">
              <span>Total: {logsQuery.data!.total}</span>
              <div className="flex gap-2">
                <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="rounded border px-2 py-1 disabled:opacity-40">
                  Prev
                </button>
                <button type="button" disabled={page * 25 >= logsQuery.data!.total} onClick={() => setPage((p) => p + 1)} className="rounded border px-2 py-1 disabled:opacity-40">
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
