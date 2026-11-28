import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Loader2, Save } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  createProjectApi,
  fetchProjectApi,
  getApiErrorMessage,
  updateProjectApi,
} from "../services/api";
import { LoadingState } from "../components/AsyncStates";

const schema = z.object({
  code: z.string().min(2, "Code must be at least 2 characters.").max(32),
  name: z.string().min(2, "Project name must be at least 2 characters.").max(180),
  description: z.string().max(4000),
  project_type: z.string().min(2),
  methodology: z.string().min(2),
  status: z.string().min(2),
  planned_start_date: z.string().min(4),
  planned_end_date: z.string().min(4),
  planned_budget: z.coerce.number().min(0),
  actual_cost_to_date: z.coerce.number().min(0),
  planned_progress: z.coerce.number().min(0).max(100),
  actual_progress: z.coerce.number().min(0).max(100),
  previous_release_slip_rate: z.coerce.number().min(0).max(1),
});

type FormValues = z.infer<typeof schema>;

function toDateInput(iso: string | null | undefined, fallbackOffsetDays = 0): string {
  if (iso) return iso.slice(0, 10);
  const dt = new Date(Date.now() + fallbackOffsetDays * 86400000);
  return dt.toISOString().slice(0, 10);
}

export function ProjectFormPage() {
  const { projectId } = useParams<{ projectId?: string }>();
  const isEdit = Boolean(projectId);
  const { activeOrganizationId } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [serverError, setServerError] = useState<string | null>(null);

  const existingQuery = useQuery({
    queryKey: ["project-detail", activeOrganizationId, projectId],
    queryFn: async () => fetchProjectApi(activeOrganizationId!, projectId!),
    enabled: Boolean(isEdit && projectId && activeOrganizationId),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      code: "",
      name: "",
      description: "",
      project_type: "web_app",
      methodology: "agile_scrum",
      status: "IN_PROGRESS",
      planned_start_date: toDateInput(null, 0),
      planned_end_date: toDateInput(null, 30),
      planned_budget: 150000,
      actual_cost_to_date: 0,
      planned_progress: 0,
      actual_progress: 0,
      previous_release_slip_rate: 0.1,
    },
  });

  useEffect(() => {
    if (isEdit && existingQuery.data) {
      const p = existingQuery.data;
      reset({
        code: p.code,
        name: p.name,
        description: p.description,
        project_type: p.project_type,
        methodology: p.methodology,
        status: p.status,
        planned_start_date: toDateInput(p.planned_start_date),
        planned_end_date: toDateInput(p.planned_end_date),
        planned_budget: p.planned_budget,
        actual_cost_to_date: p.actual_cost_to_date,
        planned_progress: p.planned_progress,
        actual_progress: p.actual_progress,
        previous_release_slip_rate: p.previous_release_slip_rate,
      });
    }
  }, [isEdit, existingQuery.data, reset]);

  const onSubmit = async (values: FormValues) => {
    setServerError(null);
    if (!activeOrganizationId) return;
    try {
      if (isEdit && projectId) {
        const updated = await updateProjectApi(activeOrganizationId, projectId, {
          name: values.name,
          description: values.description,
          project_type: values.project_type,
          methodology: values.methodology,
          status: values.status,
          planned_end_date: new Date(values.planned_end_date).toISOString(),
          planned_budget: values.planned_budget,
          actual_cost_to_date: values.actual_cost_to_date,
          planned_progress: values.planned_progress,
          actual_progress: values.actual_progress,
        });
        await queryClient.invalidateQueries({ queryKey: ["projects", activeOrganizationId] });
        await queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
        navigate(`/projects/${updated.id}`);
      } else {
        const created = await createProjectApi(activeOrganizationId, {
          code: values.code,
          name: values.name,
          description: values.description,
          project_type: values.project_type,
          methodology: values.methodology,
          planned_start_date: new Date(values.planned_start_date).toISOString(),
          planned_end_date: new Date(values.planned_end_date).toISOString(),
          planned_budget: values.planned_budget,
          planned_progress: values.planned_progress,
          actual_progress: values.actual_progress,
          previous_release_slip_rate: values.previous_release_slip_rate,
        });
        await queryClient.invalidateQueries({ queryKey: ["projects", activeOrganizationId] });
        await queryClient.invalidateQueries({ queryKey: ["dashboard-summary", activeOrganizationId] });
        navigate(`/projects/${created.id}`);
      }
    } catch (err) {
      setServerError(getApiErrorMessage(err));
    }
  };

  if (isEdit && existingQuery.isLoading) {
    return <LoadingState message="Loading project attributes..." />;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center gap-3">
        <Link
          to="/projects"
          className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            {isEdit ? "Edit Project" : "Create New Project"}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure release baselines, budget, and schedule expectations.
          </p>
        </div>
      </div>

      {serverError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {serverError}
        </div>
      )}

      <form
        onSubmit={handleSubmit(onSubmit)}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="proj-code" className="block text-xs font-semibold uppercase text-slate-500">
              Project Code
            </label>
            <input
              id="proj-code"
              type="text"
              disabled={isEdit}
              placeholder="CORE-API"
              {...register("code")}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase disabled:bg-slate-100 dark:border-slate-700 dark:bg-slate-950"
            />
            {errors.code && <p className="mt-1 text-xs text-rose-600">{errors.code.message}</p>}
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="proj-name" className="block text-xs font-semibold uppercase text-slate-500">
              Project Name
            </label>
            <input
              id="proj-name"
              type="text"
              placeholder="Core Settlement Service"
              {...register("name")}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            {errors.name && <p className="mt-1 text-xs text-rose-600">{errors.name.message}</p>}
          </div>
        </div>

        <div>
          <label htmlFor="proj-desc" className="block text-xs font-semibold uppercase text-slate-500">
            Description
          </label>
          <textarea
            id="proj-desc"
            rows={3}
            {...register("description")}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="proj-type" className="block text-xs font-semibold uppercase text-slate-500">Type</label>
            <select id="proj-type" {...register("project_type")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              <option value="web_app">Web Application</option>
              <option value="platform_api">Platform API</option>
              <option value="data_pipeline">Data Pipeline</option>
              <option value="cloud_infra">Cloud Infrastructure</option>
              <option value="mobile_app">Mobile App</option>
            </select>
          </div>
          <div>
            <label htmlFor="proj-meth" className="block text-xs font-semibold uppercase text-slate-500">Methodology</label>
            <select id="proj-meth" {...register("methodology")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              <option value="agile_scrum">Agile Scrum</option>
              <option value="kanban">Kanban</option>
              <option value="hybrid">Hybrid</option>
              <option value="waterfall">Waterfall</option>
            </select>
          </div>
          <div>
            <label htmlFor="proj-status" className="block text-xs font-semibold uppercase text-slate-500">Status</label>
            <select id="proj-status" {...register("status")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              <option value="IN_PROGRESS">In Progress</option>
              <option value="AT_RISK">At Risk</option>
              <option value="DELAYED">Delayed</option>
              <option value="COMPLETED">Completed</option>
            </select>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="proj-start" className="block text-xs font-semibold uppercase text-slate-500">Planned Start</label>
            <input id="proj-start" type="date" disabled={isEdit} {...register("planned_start_date")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="proj-end" className="block text-xs font-semibold uppercase text-slate-500">Planned End</label>
            <input id="proj-end" type="date" {...register("planned_end_date")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-4">
          <div>
            <label htmlFor="proj-pprog" className="block text-xs font-semibold uppercase text-slate-500">Planned %</label>
            <input id="proj-pprog" type="number" step="1" {...register("planned_progress")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="proj-aprog" className="block text-xs font-semibold uppercase text-slate-500">Actual %</label>
            <input id="proj-aprog" type="number" step="1" {...register("actual_progress")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="proj-budget" className="block text-xs font-semibold uppercase text-slate-500">Budget ($)</label>
            <input id="proj-budget" type="number" step="1000" {...register("planned_budget")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="proj-cost" className="block text-xs font-semibold uppercase text-slate-500">Cost To Date ($)</label>
            <input id="proj-cost" type="number" step="1000" {...register("actual_cost_to_date")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 pt-2">
          <Link to="/projects" className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700">
            Cancel
          </Link>
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            {isEdit ? "Save Changes" : "Create Project"}
          </button>
        </div>
      </form>
    </div>
  );
}
