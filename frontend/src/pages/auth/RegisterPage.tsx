import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, Gauge, Loader2, UserPlus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { getApiErrorMessage } from "../../services/api";

const registerSchema = z
  .object({
    full_name: z.string().min(2, "Full name must be at least 2 characters."),
    email: z.string().email("Enter a valid email address."),
    job_title: z.string().min(2, "Job title is required."),
    organization_name: z.string().min(2, "Organization name must be at least 2 characters."),
    password: z.string().min(8, "Password must be at least 8 characters."),
    confirm_password: z.string().min(8, "Please confirm your password."),
  })
  .refine((v) => v.password === v.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match.",
  });

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: registerAccount } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: "",
      email: "",
      job_title: "Engineering Manager",
      organization_name: "",
      password: "",
      confirm_password: "",
    },
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      await registerAccount({
        email: values.email,
        password: values.password,
        full_name: values.full_name,
        job_title: values.job_title,
        organization_name: values.organization_name,
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setServerError(getApiErrorMessage(err, "Unable to create organization account."));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-900 via-navy-900 to-slate-950 p-4">
      <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-white p-8 shadow-2xl dark:bg-slate-900">
        <div className="flex items-center gap-2.5 text-blue-600 dark:text-blue-400">
          <Gauge className="h-6 w-6" />
          <span className="text-lg font-bold text-slate-900 dark:text-white">ProjectPulse AI</span>
        </div>
        <h1 className="mt-4 text-xl font-bold text-slate-900 dark:text-white">
          Create your workspace
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Your first account becomes <span className="font-semibold">ORGANIZATION_OWNER</span> for the new tenant.
        </p>

        {serverError && (
          <div role="alert" className="mt-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{serverError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-name" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Full Name
              </label>
              <input
                id="reg-name"
                type="text"
                {...register("full_name")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.full_name && <p className="mt-1 text-xs text-rose-600">{errors.full_name.message}</p>}
            </div>
            <div>
              <label htmlFor="reg-title" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Job Title
              </label>
              <input
                id="reg-title"
                type="text"
                {...register("job_title")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.job_title && <p className="mt-1 text-xs text-rose-600">{errors.job_title.message}</p>}
            </div>
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
              Work Email
            </label>
            <input
              id="reg-email"
              type="email"
              {...register("email")}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
          </div>

          <div>
            <label htmlFor="reg-org" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
              Organization Name
            </label>
            <input
              id="reg-org"
              type="text"
              placeholder="Acme Cloud Engineering"
              {...register("organization_name")}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            {errors.organization_name && <p className="mt-1 text-xs text-rose-600">{errors.organization_name.message}</p>}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-password" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Password
              </label>
              <input
                id="reg-password"
                type="password"
                {...register("password")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
            </div>
            <div>
              <label htmlFor="reg-confirm" className="block text-xs font-semibold uppercase text-slate-600 dark:text-slate-300">
                Confirm Password
              </label>
              <input
                id="reg-confirm"
                type="password"
                {...register("confirm_password")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {errors.confirm_password && <p className="mt-1 text-xs text-rose-600">{errors.confirm_password.message}</p>}
            </div>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserPlus className="h-4 w-4" />}
            {isSubmitting ? "Provisioning workspace..." : "Create Account & Workspace"}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-slate-500 dark:text-slate-400">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-blue-600 hover:underline dark:text-blue-400">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
