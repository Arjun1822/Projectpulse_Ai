import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  fetchNotificationSettingsApi,
  getApiErrorMessage,
  updateNotificationSettingsApi,
} from "../services/api";
import { ErrorState, LoadingState } from "../components/AsyncStates";
import type { RiskLevel } from "../types";

export function NotificationSettingsPage() {
  const { activeOrganizationId } = useAuth();
  const [inApp, setInApp] = useState(true);
  const [emailEnabled, setEmailEnabled] = useState(true);
  const [minSeverity, setMinSeverity] = useState<RiskLevel>("MEDIUM");
  const [digest, setDigest] = useState<"IMMEDIATE" | "DAILY" | "WEEKLY">("IMMEDIATE");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const prefQuery = useQuery({
    queryKey: ["notif-settings", activeOrganizationId],
    queryFn: async () => fetchNotificationSettingsApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  useEffect(() => {
    if (prefQuery.data) {
      setInApp(prefQuery.data.in_app_enabled);
      setEmailEnabled(prefQuery.data.email_enabled);
      setMinSeverity(prefQuery.data.min_severity);
      setDigest(prefQuery.data.digest_frequency);
    }
  }, [prefQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId) return null;
      return updateNotificationSettingsApi(activeOrganizationId, {
        in_app_enabled: inApp,
        email_enabled: emailEnabled,
        min_severity: minSeverity,
        digest_frequency: digest,
      });
    },
    onSuccess: () => setSavedMsg("Notification preferences saved."),
    onError: (err) => setSavedMsg(getApiErrorMessage(err)),
  });

  if (prefQuery.isLoading) return <LoadingState message="Loading notification preferences..." />;
  if (prefQuery.isError) return <ErrorState message={getApiErrorMessage(prefQuery.error)} />;

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Notification Settings</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Configure threshold filters and delivery frequency for early warning alerts.
        </p>
      </div>

      {savedMsg && <div role="status" className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-900">{savedMsg}</div>}

      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <label className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
          <span>Enable In-App Early Warning Badges</span>
          <input type="checkbox" checked={inApp} onChange={(e) => setInApp(e.target.checked)} className="h-4 w-4" />
        </label>

        <label className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
          <span>Enable Email Alert Digests (when mail transport configured)</span>
          <input type="checkbox" checked={emailEnabled} onChange={(e) => setEmailEnabled(e.target.checked)} className="h-4 w-4" />
        </label>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="notif-sev" className="block text-xs font-semibold uppercase text-slate-500">Minimum Severity</label>
            <select
              id="notif-sev"
              value={minSeverity}
              onChange={(e) => setMinSeverity(e.target.value as RiskLevel)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="LOW">LOW</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HIGH">HIGH</option>
              <option value="CRITICAL">CRITICAL</option>
            </select>
          </div>
          <div>
            <label htmlFor="notif-freq" className="block text-xs font-semibold uppercase text-slate-500">Digest Frequency</label>
            <select
              id="notif-freq"
              value={digest}
              onChange={(e) => setDigest(e.target.value as "IMMEDIATE" | "DAILY" | "WEEKLY")}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="IMMEDIATE">IMMEDIATE</option>
              <option value="DAILY">DAILY</option>
              <option value="WEEKLY">WEEKLY</option>
            </select>
          </div>
        </div>

        <button
          type="button"
          disabled={saveMutation.isPending}
          onClick={() => saveMutation.mutate()}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
        >
          <Save className="h-4 w-4" /> Save Preferences
        </button>
      </div>
    </div>
  );
}
