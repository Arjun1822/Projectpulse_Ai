import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Gauge,
  KeyRound,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { getDevDemoAccounts, isClientDemoAccountsBuildAllowed } from "../../config/devDemoAccounts";
import { fetchDemoStatusApi, getApiErrorMessage } from "../../services/api";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login, sessionNotice, clearSessionNotice } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState<string | null>(null);
  const [demoAllowedByServer, setDemoAllowedByServer] = useState<boolean>(false);
  const [demoExpanded, setDemoExpanded] = useState<boolean>(false);
  const [selectedNotice, setSelectedNotice] = useState<string | null>(null);

  const clientBuildAllowsDemo = isClientDemoAccountsBuildAllowed();
  const demoAccounts = clientBuildAllowsDemo && demoAllowedByServer ? getDevDemoAccounts() : [];

  const fromPath = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/dashboard";

  useEffect(() => {
    if (!clientBuildAllowsDemo) {
      setDemoAllowedByServer(false);
      return;
    }
    let cancelled = false;
    void fetchDemoStatusApi().then((res) => {
      if (!cancelled) {
        setDemoAllowedByServer(res.enabled);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [clientBuildAllowsDemo]);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    setSelectedNotice(null);
    clearSessionNotice();
    try {
      await login(values.email, values.password);
      navigate(fromPath, { replace: true });
    } catch (err) {
      setServerError(getApiErrorMessage(err, "Invalid email or password."));
    }
  };

  const handleUseAccount = (email: string, password: string, roleLabel: string) => {
    setServerError(null);
    setValue("email", email, { shouldValidate: true, shouldDirty: true });
    setValue("password", password, { shouldValidate: true, shouldDirty: true });
    setSelectedNotice(`Credentials populated for ${email} (${roleLabel}). Click Sign In to authenticate.`);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-900 via-navy-900 to-slate-950 p-4">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-2xl border border-slate-800 bg-white shadow-2xl md:grid-cols-5 dark:bg-slate-900">
        <div className="flex flex-col justify-between bg-navy-900 p-8 text-white md:col-span-2">
          <div>
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-500 text-white">
                <Gauge className="h-5 w-5" />
              </div>
              <span className="text-lg font-bold tracking-tight">ProjectPulse AI</span>
            </div>
            <h1 className="mt-8 text-2xl font-bold leading-snug">
              Predict Release Delays Before Deadlines Slip
            </h1>
            <p className="mt-3 text-sm text-slate-300">
              Multi-tenant software delivery monitoring with deterministic baseline risk telemetry, early warnings, and granular 6-role RBAC.
            </p>
          </div>
          <div className="mt-8 space-y-2 rounded-xl border border-white/10 bg-white/5 p-4 text-xs text-slate-300">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Server-Enforced RBAC
            </div>
            <p>
              All workspace roles and permissions are verified directly by FastAPI & MySQL on every request.
            </p>
          </div>
        </div>

        <div className="p-8 md:col-span-3">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">Sign in to workspace</h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Use your organization account credentials.
          </p>

          {sessionNotice && (
            <div role="status" className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{sessionNotice}</span>
            </div>
          )}

          {selectedNotice && (
            <div role="status" className="mt-4 flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
              <KeyRound className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{selectedNotice}</span>
            </div>
          )}

          {serverError && (
            <div role="alert" className="mt-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{serverError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor="login-email" className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Work Email
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                placeholder="name@company.com"
                {...register("email")}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label htmlFor="login-password" className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                  Password
                </label>
                <Link to="/forgot-password" className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400">
                  Forgot password?
                </Link>
              </div>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                placeholder="••••••••"
                {...register("password")}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
              {isSubmitting ? "Signing in..." : "Sign In"}
            </button>
          </form>

          {demoAccounts.length > 0 && (
            <section
              aria-label="Development Demo Accounts"
              className="mt-6 rounded-xl border border-amber-200 bg-amber-50/70 dark:border-amber-800/70 dark:bg-amber-950/30"
            >
              <button
                type="button"
                aria-expanded={demoExpanded}
                onClick={() => setDemoExpanded((prev) => !prev)}
                className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-amber-950 dark:text-amber-200"
              >
                <span className="flex items-center gap-2">
                  <KeyRound className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                  Development Demo Accounts
                </span>
                {demoExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </button>

              {demoExpanded && (
                <div className="space-y-2 border-t border-amber-200 px-4 py-3 dark:border-amber-800/60">
                  <p className="text-[11px] text-amber-900 dark:text-amber-300">
                    Development-only seeded MySQL accounts. Clicking <strong>Use Account</strong> fills the login form; click <strong>Sign In</strong> to authenticate via FastAPI.
                  </p>
                  <ul className="space-y-2">
                    {demoAccounts.map((acc) => (
                      <li
                        key={acc.email}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200/80 bg-white px-3 py-2 text-xs dark:border-amber-900 dark:bg-slate-950"
                      >
                        <div>
                          <p className="font-semibold text-slate-900 dark:text-white">{acc.email}</p>
                          <p className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                            {acc.role} · {acc.roleLabel}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleUseAccount(acc.email, acc.password, acc.role)}
                          aria-label={`Use Account ${acc.email}`}
                          className="rounded-md border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-100 dark:border-blue-800 dark:bg-blue-950 dark:text-blue-300"
                        >
                          Use Account
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
            <p className="text-center text-xs text-slate-500 dark:text-slate-400">
              New organization?{" "}
              <Link to="/register" className="font-semibold text-blue-600 hover:underline dark:text-blue-400">
                Create an account
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
