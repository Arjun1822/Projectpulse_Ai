import { useQuery } from "@tanstack/react-query";
import { Check, Minus } from "lucide-react";
import { fetchPermissionsApi, fetchRolesApi, getApiErrorMessage } from "../services/api";
import { ErrorState, LoadingState } from "../components/AsyncStates";

export function RolesPermissionsPage() {
  const rolesQuery = useQuery({
    queryKey: ["rbac-roles"],
    queryFn: fetchRolesApi,
  });

  const permsQuery = useQuery({
    queryKey: ["rbac-permissions"],
    queryFn: fetchPermissionsApi,
  });

  if (rolesQuery.isLoading || permsQuery.isLoading) {
    return <LoadingState message="Loading 6-role RBAC permission matrix..." />;
  }
  if (rolesQuery.isError) {
    return <ErrorState message={getApiErrorMessage(rolesQuery.error)} />;
  }

  const roles = rolesQuery.data || [];
  const permissions = permsQuery.data || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Roles & Permission Matrix</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          26 canonical permissions mapped across 6 system roles enforced by backend dependencies.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {roles.map((role) => (
          <div key={role.id} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs font-bold text-blue-600 dark:text-blue-400">{role.name}</span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] uppercase dark:bg-slate-800">
                {role.scope}
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{role.description}</p>
            <p className="mt-2 text-[11px] font-semibold text-slate-500">{role.permissions.length} permissions</p>
          </div>
        ))}
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
              <tr>
                <th className="px-4 py-3">Permission</th>
                {roles.map((r) => (
                  <th key={r.id} className="px-3 py-3 text-center font-mono text-[10px]">
                    {r.name.replace(/_/g, " ")}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {permissions.map((perm) => (
                <tr key={perm.id}>
                  <td className="px-4 py-2.5">
                    <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">{perm.code}</span>
                    <p className="text-[11px] text-slate-500">{perm.description}</p>
                  </td>
                  {roles.map((role) => {
                    const has = role.permissions.includes(perm.code);
                    return (
                      <td key={role.id} className="px-3 py-2.5 text-center">
                        {has ? (
                          <Check className="mx-auto h-4 w-4 text-emerald-600" />
                        ) : (
                          <Minus className="mx-auto h-3.5 w-3.5 text-slate-300 dark:text-slate-700" />
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
