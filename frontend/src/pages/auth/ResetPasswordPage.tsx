import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, Gauge, KeyRound, Loader2 } from "lucide-react";
import { getApiErrorMessage, resetPasswordApi } from "../../services/api";

const schema = z
  .object({
    token: z.string().min(16, "Enter the reset token."),
    new_password: z.string().min(8, "Password must be at least 8 characters."),
    confirm_password: z.string().min(8, "Confirm your new password."),
  })
  .refine((v) => v.new_password === v.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match.",
  });

type FormValues = z.infer<typeof schema>;

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const [doneMessage, setDoneMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { token: searchParams.get("token") || "", new_password: "", confirm_password: "" },
  });

  const onSubmit = async (values: FormValues) => {
    setError(null);
    try {
      const res = await resetPasswordApi({ token: values.token, new_password: values.new_password });
      setDoneMessage(res.message);
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid or expired reset token."));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-white p-8 shadow-xl dark:bg-slate-900">
        <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400">
          <Gauge className="h-5 w-5" />
          <span className="font-bold text-slate-900 dark:text-white">ProjectPulse AI</span>
        </div>
        <h1 className="mt-4 text-xl font-bold text-slate-900 dark:text-white">Reset password</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Existing refresh sessions will be revoked upon password update.
        </p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}

        {doneMessage ? (
          <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              <span>Password updated</span>
            </div>
            <p className="mt-1 text-xs">{doneMessage}</p>
            <Link to="/login" className="mt-3 inline-block text-xs font-semibold text-blue-600 hover:underline">
              Proceed to Sign In →
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor="reset-token" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Reset Token
              </label>
              <input
                id="reset-token"
                type="text"
                {...register("token")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.token && <p className="mt-1 text-xs text-rose-600">{errors.token.message}</p>}
            </div>
            <div>
              <label htmlFor="reset-pw" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                New Password
              </label>
              <input
                id="reset-pw"
                type="password"
                {...register("new_password")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.new_password && <p className="mt-1 text-xs text-rose-600">{errors.new_password.message}</p>}
            </div>
            <div>
              <label htmlFor="reset-cpw" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Confirm New Password
              </label>
              <input
                id="reset-cpw"
                type="password"
                {...register("confirm_password")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.confirm_password && <p className="mt-1 text-xs text-rose-600">{errors.confirm_password.message}</p>}
            </div>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
              Update Password
            </button>
          </form>
        )}

        <div className="mt-6 text-center text-xs">
          <Link to="/login" className="text-slate-500 hover:underline">Back to Sign In</Link>
        </div>
      </div>
    </div>
  );
}
