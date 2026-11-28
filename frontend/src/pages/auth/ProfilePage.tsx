import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { CheckCircle2, Save, Shield } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { getApiErrorMessage, updateProfileApi } from "../../services/api";

const schema = z.object({
  full_name: z.string().min(2, "Name must be at least 2 characters."),
  job_title: z.string().min(2, "Job title must be at least 2 characters."),
});

type ProfileFormValues = z.infer<typeof schema>;

export function ProfilePage() {
  const { user, memberships, currentRole, permissions, refreshAuthState } = useAuth();
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(schema),
    values: {
      full_name: user?.full_name || "",
      job_title: user?.job_title || "",
    },
  });

  const onSubmit = async (values: ProfileFormValues) => {
    setSavedNotice(null);
    setErrorNotice(null);
    try {
      await updateProfileApi(values);
      await refreshAuthState();
      setSavedNotice("Account profile updated.");
    } catch (err) {
      setErrorNotice(getApiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Account Profile</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Manage your profile details and review your workspace access.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Profile Details</h2>
          {savedNotice && (
            <div className="mt-3 flex items-center gap-2 rounded-lg bg-emerald-50 p-2.5 text-xs text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{savedNotice}</span>
            </div>
          )}
          {errorNotice && (
            <div role="alert" className="mt-3 rounded-lg bg-rose-50 p-2.5 text-xs text-rose-800">
              {errorNotice}
            </div>
          )}
          <form onSubmit={handleSubmit(onSubmit)} className="mt-4 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500">Email</label>
              <input
                type="text"
                disabled
                value={user?.email || ""}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label htmlFor="profile-name" className="block text-xs font-semibold uppercase text-slate-500">
                Full Name
              </label>
              <input
                id="profile-name"
                type="text"
                {...register("full_name")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.full_name && <p className="mt-1 text-xs text-rose-600">{errors.full_name.message}</p>}
            </div>
            <div>
              <label htmlFor="profile-title" className="block text-xs font-semibold uppercase text-slate-500">
                Job Title
              </label>
              <input
                id="profile-title"
                type="text"
                {...register("job_title")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.job_title && <p className="mt-1 text-xs text-rose-600">{errors.job_title.message}</p>}
            </div>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <Save className="h-4 w-4" />
              Save Profile
            </button>
          </form>
        </div>

        <div className="space-y-6 lg:col-span-2">
          <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-base font-semibold">Organization Memberships</h2>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                    <th className="pb-2">Organization</th>
                    <th className="pb-2">Role</th>
                    <th className="pb-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {memberships.map((m) => (
                    <tr key={m.organization_id}>
                      <td className="py-2.5 font-medium">{m.organization_name}</td>
                      <td className="py-2.5 text-xs font-medium">{m.role_name.replace(/_/g, " ")}</td>
                      <td className="py-2.5 text-xs uppercase text-emerald-600">{m.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold">Workspace Permissions ({permissions.size})</h2>
              <span className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
                <Shield className="h-3.5 w-3.5" />
                {currentRole ? currentRole.replace(/_/g, " ") : "Member"}
              </span>
            </div>
            <div className="mt-4 flex flex-wrap gap-1.5">
              {Array.from(permissions)
                .sort()
                .map((perm) => (
                  <span
                    key={perm}
                    className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 font-mono text-[11px] text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  >
                    {perm}
                  </span>
                ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
