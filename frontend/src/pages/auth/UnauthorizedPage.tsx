import { Link, useLocation } from "react-router-dom";
import { ShieldOff } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

export function UnauthorizedPage() {
  const { currentRole, activeOrganization } = useAuth();
  const location = useLocation();
  const state = location.state as { missingPermission?: string; from?: string } | null;

  return (
    <div className="flex min-h-[75vh] items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl border border-rose-200 bg-white p-8 text-center shadow-sm dark:border-rose-900/50 dark:bg-slate-900">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-rose-100 text-rose-600 dark:bg-rose-950 dark:text-rose-400">
          <ShieldOff className="h-6 w-6" />
        </div>
        <h1 className="mt-4 text-xl font-bold text-slate-900 dark:text-white">403 · Access Restricted</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          Your current workspace role ({currentRole || "None"} in{" "}
          {activeOrganization?.name || "this organization"}) lacks permission to access this screen.
        </p>
        {state?.missingPermission && (
          <p className="mt-2 rounded-lg bg-slate-100 px-3 py-1.5 font-mono text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-300">
            Required permission: {state.missingPermission}
          </p>
        )}
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            to="/dashboard"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Return to Dashboard
          </Link>
          <Link
            to="/profile"
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            View My Permissions
          </Link>
        </div>
      </div>
    </div>
  );
}
