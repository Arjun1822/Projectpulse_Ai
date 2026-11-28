import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { FlaskConical, Loader2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { fetchProjectsApi, simulateWhatIfApi } from "../services/api";
import { DriverContributionsBarChart } from "../components/RiskCharts";
import { RiskBadge } from "../components/StatusBadge";

export function WhatIfSimulationPage() {
  const { activeOrganizationId } = useAuth();
  const [searchParams] = useSearchParams();
  const [projectId, setProjectId] = useState(searchParams.get("project") || "");

  const [capacityDelta, setCapacityDelta] = useState(0.2);
  const [overdueReduction, setOverdueReduction] = useState(0.5);
  const [blockedReduction, setBlockedReduction] = useState(0.5);
  const [scopeReduction, setScopeReduction] = useState(1);
  const [sprintBoost, setSprintBoost] = useState(0.15);

  const projectsQuery = useQuery({
    queryKey: ["projects-whatif", activeOrganizationId],
    queryFn: async () => fetchProjectsApi(activeOrganizationId!, { page_size: 50 }),
    enabled: Boolean(activeOrganizationId),
  });

  const targetProjId = projectId || projectsQuery.data?.items[0]?.id || "";

  const simMutation = useMutation({
    mutationFn: async () => {
      return simulateWhatIfApi(activeOrganizationId!, targetProjId, {
        team_capacity_ratio_delta: capacityDelta,
        overdue_task_reduction_pct: overdueReduction,
        blocked_task_reduction_pct: blockedReduction,
        scope_change_reduction: scopeReduction,
        sprint_completion_boost: sprintBoost,
      });
    },
  });

  const result = simMutation.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">What-If Risk Simulator</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Simulate how staffing, scope reduction, and blocker changes affect project delivery risk.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <div>
            <label htmlFor="sim-proj" className="block text-xs font-semibold uppercase text-slate-500">Target Project</label>
            <select
              id="sim-proj"
              value={targetProjId}
              onChange={(e) => setProjectId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              {(projectsQuery.data?.items || []).map((p) => (
                <option key={p.id} value={p.id}>{p.code} · {p.name}</option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Team Capacity Delta</span>
              <span>{capacityDelta >= 0 ? `+${Math.round(capacityDelta * 100)}%` : `${Math.round(capacityDelta * 100)}%`}</span>
            </div>
            <input type="range" min={-0.5} max={0.8} step={0.05} value={capacityDelta} onChange={(e) => setCapacityDelta(Number(e.target.value))} className="mt-1 w-full" />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Overdue Task Reduction</span>
              <span>{Math.round(overdueReduction * 100)}%</span>
            </div>
            <input type="range" min={0} max={1} step={0.1} value={overdueReduction} onChange={(e) => setOverdueReduction(Number(e.target.value))} className="mt-1 w-full" />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Blocked Task Resolution</span>
              <span>{Math.round(blockedReduction * 100)}%</span>
            </div>
            <input type="range" min={0} max={1} step={0.1} value={blockedReduction} onChange={(e) => setBlockedReduction(Number(e.target.value))} className="mt-1 w-full" />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Scope-Change Items Deferred</span>
              <span>{scopeReduction} items</span>
            </div>
            <input type="range" min={0} max={10} step={1} value={scopeReduction} onChange={(e) => setScopeReduction(Number(e.target.value))} className="mt-1 w-full" />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Sprint Completion Velocity Boost</span>
              <span>+{Math.round(sprintBoost * 100)}%</span>
            </div>
            <input type="range" min={-0.2} max={0.5} step={0.05} value={sprintBoost} onChange={(e) => setSprintBoost(Number(e.target.value))} className="mt-1 w-full" />
          </div>

          <button
            type="button"
            disabled={!targetProjId || simMutation.isPending}
            onClick={() => simMutation.mutate()}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            {simMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <FlaskConical className="h-4 w-4" />}
            Run Hypothetical Simulation
          </button>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 lg:col-span-3 dark:border-slate-800 dark:bg-slate-900">
          {!result ? (
            <div className="flex h-full min-h-[280px] flex-col items-center justify-center text-center text-sm text-slate-500">
              <FlaskConical className="mb-2 h-8 w-8 text-blue-500" />
              <p>Adjust intervention sliders and run simulation to compare current vs hypothetical delay risk.</p>
            </div>
          ) : (
            <div className="space-y-5">
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
                Hypothetical scenario only — simulation results are not saved to the project.
              </div>
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <p className="text-xs text-slate-500">Current Score</p>
                  <p className="mt-1 text-2xl font-bold">{result.original_risk_score}/100</p>
                  <div className="mt-1"><RiskBadge level={result.original_risk_level} /></div>
                </div>
                <div className="rounded-lg border border-blue-200 bg-blue-50/50 p-3 dark:border-blue-800 dark:bg-blue-950/30">
                  <p className="text-xs text-slate-500">Simulated Score</p>
                  <p className="mt-1 text-2xl font-bold">{result.simulated_risk_score}/100</p>
                  <div className="mt-1"><RiskBadge level={result.simulated_risk_level} /></div>
                </div>
                <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <p className="text-xs text-slate-500">Projected Risk Delta</p>
                  <p className={`mt-1 text-2xl font-bold ${result.risk_delta <= 0 ? "text-emerald-600" : "text-rose-600"}`}>
                    {result.risk_delta > 0 ? `+${result.risk_delta}` : result.risk_delta} pts
                  </p>
                </div>
              </div>
              <DriverContributionsBarChart drivers={result.simulated_drivers} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
