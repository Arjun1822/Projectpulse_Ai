import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  assignProjectMemberApi,
  fetchOrgMembersApi,
  fetchProjectMembersApi,
  fetchProjectsApi,
  getApiErrorMessage,
  removeProjectMemberApi,
} from "../services/api";
import { Can } from "../components/Can";
import { ErrorState, LoadingState } from "../components/AsyncStates";

export function TeamsPage() {
  const { activeOrganizationId, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [selectedProjId, setSelectedProjId] = useState("");
  const [userId, setUserId] = useState("");
  const [projRole, setProjRole] = useState("TEAM_MEMBER");
  const [msg, setMsg] = useState<string | null>(null);

  const projectsQuery = useQuery({
    queryKey: ["projects-teams", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 50 }),
    enabled: Boolean(activeOrganizationId),
  });

  const targetProjId = selectedProjId || projectsQuery.data?.items[0]?.id || "";

  const projMembersQuery = useQuery({
    queryKey: ["teams-proj-members", activeOrganizationId, targetProjId],
    queryFn: async () => fetchProjectMembersApi(activeOrganizationId!, targetProjId),
    enabled: Boolean(activeOrganizationId && targetProjId),
  });

  const orgMembersQuery = useQuery({
    queryKey: ["teams-org-members", activeOrganizationId],
    queryFn: async () => fetchOrgMembersApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId && hasPermission("users:read")),
  });

  const assignMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId || !targetProjId || !userId) return null;
      return assignProjectMemberApi(activeOrganizationId, targetProjId, { user_id: userId, project_role: projRole });
    },
    onSuccess: () => {
      setUserId("");
      setMsg("Project roster updated.");
      void queryClient.invalidateQueries({ queryKey: ["teams-proj-members", activeOrganizationId, targetProjId] });
    },
    onError: (err) => setMsg(getApiErrorMessage(err)),
  });

  const removeMutation = useMutation({
    mutationFn: async (uid: string) => {
      if (!activeOrganizationId || !targetProjId) return;
      await removeProjectMemberApi(activeOrganizationId, targetProjId, uid);
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["teams-proj-members", activeOrganizationId, targetProjId] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Project Teams</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Manage which workspace members are assigned to each project.
          </p>
        </div>
        <select
          aria-label="Select project roster"
          value={targetProjId}
          onChange={(e) => setSelectedProjId(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          {(projectsQuery.data?.items || []).map((p) => (
            <option key={p.id} value={p.id}>{p.code} · {p.name}</option>
          ))}
        </select>
      </div>

      {msg && <div role="status" className="rounded-lg bg-blue-50 p-3 text-xs text-blue-900">{msg}</div>}

      <Can permission="projects:update">
        <div className="flex flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <select
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">Select member...</option>
            {(orgMembersQuery.data || []).map((m) => (
              <option key={m.user_id} value={m.user_id}>{m.full_name} ({m.email})</option>
            ))}
          </select>
          <select
            value={projRole}
            onChange={(e) => setProjRole(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="PROJECT_MANAGER">Project Manager</option>
            <option value="TEAM_MEMBER">Team Member</option>
            <option value="VIEWER">Viewer</option>
          </select>
          <button
            type="button"
            disabled={!userId || !targetProjId}
            onClick={() => assignMutation.mutate()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
          >
            <UserPlus className="h-4 w-4" /> Assign to Project
          </button>
        </div>
      </Can>

      {projMembersQuery.isLoading ? (
        <LoadingState message="Loading project team..." />
      ) : projMembersQuery.isError ? (
        <ErrorState message={getApiErrorMessage(projMembersQuery.error)} />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
              <tr>
                <th className="px-4 py-3">Member</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Project Role</th>
                <th className="px-4 py-3 text-right">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(projMembersQuery.data || []).map((pm) => (
                <tr key={pm.id}>
                  <td className="px-4 py-3 font-medium">{pm.full_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{pm.email}</td>
                  <td className="px-4 py-3 text-xs font-medium">{pm.project_role.replace(/_/g, " ")}</td>
                  <td className="px-4 py-3 text-right">
                    <Can permission="projects:update">
                      <button
                        type="button"
                        onClick={() => removeMutation.mutate(pm.user_id)}
                        className="rounded p-1.5 text-rose-600 hover:bg-rose-50"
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
    </div>
  );
}
