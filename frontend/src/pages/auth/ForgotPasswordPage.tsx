import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link } from "react-router-dom";
import { CheckCircle2, Gauge, Loader2, Mail } from "lucide-react";
import { forgotPasswordApi, getApiErrorMessage } from "../../services/api";

const schema = z.object({ email: z.string().email("Enter a valid email address.") });

export function ForgotPasswordPage() {
  const [result, setResult] = useState<{ message: string; token?: string | null } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<{ email: string }>({ resolver: zodResolver(schema) });

  const onSubmit = async (values: { email: string }) => {
    setError(null);
    try {
      const res = await forgotPasswordApi(values.email);
      setResult({ message: res.message, token: res.reset_token_preview });
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-white p-8 shadow-xl dark:bg-slate-900">
        <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400">
          <Gauge className="h-5 w-5" />
          <span className="font-bold text-slate-900 dark:text-white">ProjectPulse AI</span>
        </div>
        <h1 className="mt-4 text-xl font-bold text-slate-900 dark:text-white">Forgot password</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Request a single-use password reset token linked to your account.
        </p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}

        {result ? (
          <div className="mt-5 space-y-4 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
              <p>{result.message}</p>
            </div>
            {result.token && (
              <div className="rounded-lg border border-emerald-300 bg-white p-3 text-slate-800 dark:bg-slate-950 dark:text-slate-200">
                <p className="font-semibold">Local Development Reset Token Preview:</p>
                <code className="mt-1 block break-all text-[11px]">{result.token}</code>
                <Link
                  to={`/reset-password?token=${encodeURIComponent(result.token)}`}
                  className="mt-2 inline-block font-semibold text-blue-600 hover:underline"
                >
                  Continue to Reset Password →
                </Link>
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor="forgot-email" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Email Address
              </label>
              <input
                id="forgot-email"
                type="email"
                {...register("email")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
            </div>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mail className="h-4 w-4" />}
              Generate Reset Token
            </button>
          </form>
        )}

        <div className="mt-6 flex justify-between text-xs text-slate-500">
          <Link to="/login" className="hover:underline">Back to Sign In</Link>
          <Link to="/reset-password" className="text-blue-600 hover:underline">Have a token?</Link>
        </div>
      </div>
    </div>
  );
}
