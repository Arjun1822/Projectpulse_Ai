import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  addOrgMemberApi,
  fetchOrgMembersApi,
  getApiErrorMessage,
  removeOrgMemberApi,
  updateOrgMemberApi,
} from "../services/api";
import { Can } from "../components/Can";
import { ErrorState, LoadingState } from "../components/AsyncStates";
import { StatusBadge } from "../components/StatusBadge";
import type { RoleName } from "../types";

const SYSTEM_ROLES: RoleName[] = [
  "PLATFORM_ADMIN",
  "ORGANIZATION_OWNER",
  "ORGANIZATION_ADMIN",
  "PROJECT_MANAGER",
  "TEAM_MEMBER",
  "VIEWER",
];

export function UsersPage() {
  const { activeOrganizationId, currentRole } = useAuth();
  const queryClient = useQueryClient();

  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [roleName, setRoleName] = useState<RoleName>("PROJECT_MANAGER");
  const [initialPassword, setInitialPassword] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const membersQuery = useQuery({
    queryKey: ["admin-users", activeOrganizationId],
    queryFn: async () => fetchOrgMembersApi(activeOrganizationId!),
    enabled: Boolean(activeOrganizationId),
  });

  const addMutation = useMutation({
    mutationFn: async () => {
      if (!activeOrganizationId) return null;
      return addOrgMemberApi(activeOrganizationId, {
        email: email.trim(),
        full_name: fullName.trim(),
        job_title: "Member",
        role_name: roleName,
        initial_password: initialPassword.trim() || undefined,
      });
    },
    onSuccess: (m) => {
      setEmail("");
      setFullName("");
      setInitialPassword("");
      setNotice(`Added ${m?.email} as ${m?.role_name}.`);
      void queryClient.invalidateQueries({ queryKey: ["admin-users", activeOrganizationId] });
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  const updateMutation = useMutation({
    mutationFn: async ({
      userId,
      payload,
    }: {
      userId: string;
      payload: { role_name?: string; is_active?: boolean };
    }) => {
      if (!activeOrganizationId) return null;
      return updateOrgMemberApi(activeOrganizationId, userId, payload);
    },
    onSuccess: () => {
      setNotice("Member role or active status updated.");
      void queryClient.invalidateQueries({ queryKey: ["admin-users", activeOrganizationId] });
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  const removeMutation = useMutation({
    mutationFn: async (userId: string) => {
      if (!activeOrganizationId) return;
      await removeOrgMemberApi(activeOrganizationId, userId);
    },
    onSuccess: () => {
      setNotice("Member removed from organization.");
      void queryClient.invalidateQueries({ queryKey: ["admin-users", activeOrganizationId] });
    },
    onError: (err) => setNotice(getApiErrorMessage(err)),
  });

  const assignableRoles = SYSTEM_ROLES.filter((r) => {
    if (currentRole === "ORGANIZATION_ADMIN") {
      return !["PLATFORM_ADMIN", "ORGANIZATION_OWNER"].includes(r);
    }
    if (currentRole === "ORGANIZATION_OWNER") {
      return r !== "PLATFORM_ADMIN";
    }
    return true;
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">User & Membership Administration</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Invite workspace members, assign RBAC roles, or deactivate access with server-enforced privilege checks.
        </p>
      </div>

      {notice && (
        <div role="status" className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
          {notice}
        </div>
      )}

      <Can permission="users:create">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Add or Invite Member</h2>
          <div className="grid gap-3 sm:grid-cols-5">
            <input type="email" placeholder="colleague@org.com" value={email} onChange={(e) => setEmail(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
            <input type="text" placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
            <select value={roleName} onChange={(e) => setRoleName(e.target.value as RoleName)} className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-950">
              {assignableRoles.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
            <input type="password" placeholder="Temp Password (optional)" value={initialPassword} onChange={(e) => setInitialPassword(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
            <button
              type="button"
              disabled={!email.trim() || !fullName.trim() || addMutation.isPending}
              onClick={() => addMutation.mutate()}
              className="inline-flex items-center justify-center gap-1 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              <UserPlus className="h-4 w-4" /> Add Member
            </button>
          </div>
        </div>
      </Can>

      {membersQuery.isLoading ? (
        <LoadingState message="Loading organization members..." />
      ) : membersQuery.isError ? (
        <ErrorState message={getApiErrorMessage(membersQuery.error)} onRetry={() => void membersQuery.refetch()} />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Account State</th>
                  <th className="px-4 py-3 text-right">Controls</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(membersQuery.data || []).map((m) => (
                  <tr key={m.id}>
                    <td className="px-4 py-3">
                      <p className="font-semibold">{m.full_name}</p>
                      <p className="text-xs text-slate-500">{m.email} · {m.job_title}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Can permission="roles:assign" fallback={<span className="font-mono text-xs">{m.role_name}</span>}>
                        <select
                          aria-label={`Role for ${m.email}`}
                          value={m.role_name}
                          onChange={(e) =>
                            updateMutation.mutate({ userId: m.user_id, payload: { role_name: e.target.value } })
                          }
                          className="rounded border border-slate-300 px-2 py-1 font-mono text-xs dark:border-slate-700 dark:bg-slate-950"
                        >
                          {SYSTEM_ROLES.map((r) => (
                            <option key={r} value={r}>{r}</option>
                          ))}
                        </select>
                      </Can>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={m.user_is_active ? m.status : "DEACTIVATED"} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Can permission="users:deactivate">
                        <div className="inline-flex gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              updateMutation.mutate({
                                userId: m.user_id,
                                payload: { is_active: !m.user_is_active },
                              })
                            }
                            className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:border-slate-700"
                          >
                            {m.user_is_active ? "Deactivate" : "Reactivate"}
                          </button>
                          <button
                            type="button"
                            onClick={() => removeMutation.mutate(m.user_id)}
                            className="rounded border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                          >
                            Remove
                          </button>
                        </div>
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
