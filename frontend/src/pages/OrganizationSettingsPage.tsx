import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Save } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { createOrganizationApi, getApiErrorMessage, updateOrganizationApi } from "../services/api";

export function OrganizationSettingsPage() {
  const { activeOrganization, refreshAuthState, switchOrganization } = useAuth();
  const queryClient = useQueryClient();

  const [name, setName] = useState(activeOrganization?.name || "");
  const [industry, setIndustry] = useState(activeOrganization?.industry || "");
  const [toleranceDays, setToleranceDays] = useState<number>(
    Number(activeOrganization?.settings_json?.delay_tolerance_days ?? 3)
  );
  const [newOrgName, setNewOrgName] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const updateMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganization) return null;
      return updateOrganizationApi(activeOrganization.id, {
        name: name.trim(),
        industry: industry.trim(),
        settings_json: { delay_tolerance_days: toleranceDays },
      });
    },
    onSuccess: async () => {
      await refreshAuthState();
      void queryClient.invalidateQueries();
      setNotice("Organization settings updated in MySQL.");
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  const createOrgMutation = useMutation({
    mutationFn: async () => {
      if (!newOrgName.trim()) return null;
      return createOrganizationApi({ name: newOrgName.trim(), industry: "Software Engineering" });
    },
    onSuccess: async (org) => {
      setNewOrgName("");
      await refreshAuthState();
      if (org) switchOrganization(org.id);
      setNotice(`Workspace "${org?.name}" created.`);
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Organization Settings</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Configure workspace metadata, delay tolerance policy, or provision an isolated organization tenant.
        </p>
      </div>

      {notice && (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          {notice}
        </div>
      )}

      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold">Active Workspace Configuration</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="org-name" className="block text-xs font-semibold uppercase text-slate-500">Organization Name</label>
            <input id="org-name" type="text" value={name} onChange={(e) => setName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="org-ind" className="block text-xs font-semibold uppercase text-slate-500">Industry</label>
            <input id="org-ind" type="text" value={industry} onChange={(e) => setIndustry(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
        </div>
        <div>
          <label htmlFor="org-tol" className="block text-xs font-semibold uppercase text-slate-500">Release Delay Tolerance (Days)</label>
          <input id="org-tol" type="number" min={0} max={30} value={toleranceDays} onChange={(e) => setToleranceDays(Number(e.target.value))} className="mt-1 w-40 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
        </div>
        <button
          type="button"
          disabled={updateMutation.isPending}
          onClick={() => updateMutation.mutate()}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
        >
          <Save className="h-4 w-4" /> Save Organization Settings
        </button>
      </div>

      <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold">Create Additional Organization Tenant</h2>
        <div className="flex gap-3">
          <input
            type="text"
            placeholder="New Workspace Name"
            value={newOrgName}
            onChange={(e) => setNewOrgName(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button
            type="button"
            disabled={!newOrgName.trim() || createOrgMutation.isPending}
            onClick={() => createOrgMutation.mutate()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50 dark:bg-blue-600"
          >
            <Plus className="h-4 w-4" /> Create Organization
          </button>
        </div>
      </div>
    </div>
  );
}
