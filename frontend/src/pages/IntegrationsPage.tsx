import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link2, RefreshCw } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  connectJiraApi,
  fetchIntegrationsApi,
  getApiErrorMessage,
  syncJiraApi,
} from "../services/api";
import { Can } from "../components/Can";
import { ErrorState, LoadingState } from "../components/AsyncStates";
import { StatusBadge } from "../components/StatusBadge";

export function IntegrationsPage() {
  const { activeOrganizationId } = useAuth();
  const queryClient = useQueryClient();

  const [name, setName] = useState("Jira Cloud");
  const [baseUrl, setBaseUrl] = useState("https://your-org.atlassian.net");
  const [projectKey, setProjectKey] = useState("CORE");
  const [authMode, setAuthMode] = useState<"oauth2" | "api_token">("oauth2");
  const [notice, setNotice] = useState<string | null>(null);

  const intQuery = useQuery({
    queryKey: ["integrations", activeOrganizationId],
    queryFn: async () => fetchIntegrationsApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  const connectMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId) return null;
      return connectJiraApi(activeOrganizationId, { name, base_url: baseUrl, project_key: projectKey, auth_mode: authMode });
    },
    onSuccess: () => {
      setNotice("Jira metadata saved cleanly.");
      void queryClient.invalidateQueries({ queryKey: ["integrations", activeOrganizationId] });
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  const syncMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId) return null;
      return syncJiraApi(activeOrganizationId);
    },
    onSuccess: (res) => {
      setNotice(res?.last_sync_status || "Sync validated.");
      void queryClient.invalidateQueries({ queryKey: ["integrations", activeOrganizationId] });
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Jira Cloud & External Integrations</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Manage external issue-tracker endpoints. Live remote pulls require Atlassian OAuth credentials outside this local environment.
        </p>
      </div>

      {notice && (
        <div role="status" className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
          {notice}
        </div>
      )}

      <Can permission="integrations:manage">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Configure Jira Connection</h2>
          <div className="grid gap-3 sm:grid-cols-4">
            <input type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="Connection Name" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
            <input type="url" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://org.atlassian.net" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
            <input type="text" value={projectKey} onChange={(e) => setProjectKey(e.target.value)} placeholder="Project Key" className="rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase dark:border-slate-700 dark:bg-slate-950" />
            <div className="flex gap-2">
              <select value={authMode} onChange={(e) => setAuthMode(e.target.value as "oauth2" | "api_token")} className="rounded-lg border border-slate-300 px-2 py-2 text-xs dark:border-slate-700 dark:bg-slate-950">
                <option value="oauth2">OAuth 2.0</option>
                <option value="api_token">API Token</option>
              </select>
              <button
                type="button"
                disabled={connectMutation.isPending}
                onClick={() => connectMutation.mutate()}
                className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white"
              >
                <Link2 className="h-3.5 w-3.5" /> Save
              </button>
            </div>
          </div>
        </div>
      </Can>

      {intQuery.isLoading ? (
        <LoadingState message="Loading integrations..." />
      ) : intQuery.isError ? (
        <ErrorState message={getApiErrorMessage(intQuery.error)} onRetry={() => void intQuery.refetch()} />
      ) : (
        <div className="space-y-3">
          {(intQuery.data || []).map((cfg) => (
            <div key={cfg.id} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-semibold">{cfg.name}</h3>
                  <StatusBadge value={cfg.status} />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {cfg.base_url} · Key: <code>{cfg.project_key}</code> · Auth: {cfg.auth_mode}
                </p>
                {cfg.last_sync_status && (
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{cfg.last_sync_status}</p>
                )}
              </div>
              <Can permission="integrations:manage">
                <button
                  type="button"
                  disabled={syncMutation.isPending}
                  onClick={() => syncMutation.mutate()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Validate / Dry-Run Sync
                </button>
              </Can>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
