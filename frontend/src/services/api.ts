import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";
import type {
  AlertItem,
  AuthTokenResponse,
  CurrentUserResponse,
  DashboardSummary,
  IntegrationConfig,
  NotificationPreference,
  Organization,
  OrganizationMember,
  PaginatedAuditLogs,
  PaginatedProjects,
  PermissionItem,
  Prediction,
  Project,
  ProjectMember,
  RecommendationItem,
  ResourceAllocation,
  RiskTrendPoint,
  RoleDefinition,
  Sprint,
  TaskDependency,
  TaskItem,
  User,
  WhatIfSimulationResult,
} from "../types";

export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface DatabaseHealthStatus {
  status: string;
  timestamp: string;
  connected: boolean;
  dialect: string;
  server_version: string | null;
  database: string | null;
  error: string | null;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

interface TokenBridge {
  getAccessToken: () => string | null;
  getRefreshToken: () => string | null;
  onTokensRefreshed: (accessToken: string, refreshToken: string) => void;
  onSessionExpired: () => void;
}

let tokenBridge: TokenBridge | null = null;
let pendingRefreshPromise: Promise<string | null> | null = null;

export function configureApiAuthBridge(bridge: TokenBridge | null): void {
  tokenBridge = bridge;
}

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenBridge?.getAccessToken();
  if (token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    const url = originalRequest?.url || "";
    const isAuthRoute =
      url.includes("/auth/login") ||
      url.includes("/auth/register") ||
      url.includes("/auth/refresh");

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry && !isAuthRoute && tokenBridge) {
      originalRequest._retry = true;
      const refreshTok = tokenBridge.getRefreshToken();
      if (!refreshTok) {
        tokenBridge.onSessionExpired();
        return Promise.reject(error);
      }
      if (!pendingRefreshPromise) {
        pendingRefreshPromise = axios
          .post<AuthTokenResponse>(`${API_BASE_URL}/auth/refresh`, { refresh_token: refreshTok })
          .then((res) => {
            tokenBridge?.onTokensRefreshed(res.data.access_token, res.data.refresh_token);
            return res.data.access_token;
          })
          .catch(() => {
            tokenBridge?.onSessionExpired();
            return null;
          })
          .finally(() => {
            pendingRefreshPromise = null;
          });
      }
      const nextAccess = await pendingRefreshPromise;
      if (nextAccess) {
        originalRequest.headers.Authorization = `Bearer ${nextAccess}`;
        return apiClient(originalRequest);
      }
    }
    return Promise.reject(error);
  }
);

export function getApiErrorMessage(err: unknown, fallback = "An unexpected request error occurred."): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { detail?: string } | undefined;
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return fallback;
}

// Health
export async function fetchApiHealth(): Promise<HealthStatus> {
  const response = await apiClient.get<HealthStatus>("/health");
  return response.data;
}

export async function fetchDatabaseHealth(): Promise<DatabaseHealthStatus> {
  const response = await apiClient.get<DatabaseHealthStatus>("/health/db", {
    validateStatus: (status) => status === 200 || status === 503,
  });
  return response.data;
}

// Authentication
export async function fetchDemoStatusApi(): Promise<{ enabled: boolean }> {
  try {
    const res = await apiClient.get<{ enabled: boolean }>("/auth/demo-status");
    return { enabled: Boolean(res.data?.enabled) };
  } catch {
    return { enabled: false };
  }
}

export async function loginApi(payload: { email: string; password: string }): Promise<AuthTokenResponse> {
  const res = await apiClient.post<AuthTokenResponse>("/auth/login", payload);
  return res.data;
}

export async function registerApi(payload: {
  email: string;
  password: string;
  full_name: string;
  job_title: string;
  organization_name: string;
}): Promise<AuthTokenResponse> {
  const res = await apiClient.post<AuthTokenResponse>("/auth/register", payload);
  return res.data;
}

export async function logoutApi(refreshToken: string | null): Promise<void> {
  await apiClient.post("/auth/logout", { refresh_token: refreshToken });
}

export async function fetchCurrentUserApi(): Promise<CurrentUserResponse> {
  const res = await apiClient.get<CurrentUserResponse>("/auth/me");
  return res.data;
}

export async function updateProfileApi(payload: { full_name?: string; job_title?: string }): Promise<User> {
  const res = await apiClient.patch<User>("/auth/me", payload);
  return res.data;
}

export async function forgotPasswordApi(email: string): Promise<{ message: string; reset_token_preview?: string | null }> {
  const res = await apiClient.post("/auth/forgot-password", { email });
  return res.data;
}

export async function resetPasswordApi(payload: { token: string; new_password: string }): Promise<{ message: string }> {
  const res = await apiClient.post("/auth/reset-password", payload);
  return res.data;
}

// Roles, Permissions, Organizations & Members
export async function fetchRolesApi(): Promise<RoleDefinition[]> {
  const res = await apiClient.get<RoleDefinition[]>("/roles");
  return res.data;
}

export async function fetchPermissionsApi(): Promise<PermissionItem[]> {
  const res = await apiClient.get<PermissionItem[]>("/permissions");
  return res.data;
}

export async function fetchOrganizationsApi(): Promise<Organization[]> {
  const res = await apiClient.get<Organization[]>("/organizations");
  return res.data;
}

export async function createOrganizationApi(payload: { name: string; industry: string }): Promise<Organization> {
  const res = await apiClient.post<Organization>("/organizations", payload);
  return res.data;
}

export async function updateOrganizationApi(
  orgId: string,
  payload: { name?: string; industry?: string; settings_json?: Record<string, unknown> }
): Promise<Organization> {
  const res = await apiClient.patch<Organization>(`/organizations/${orgId}`, payload);
  return res.data;
}

export async function fetchOrgMembersApi(orgId: string): Promise<OrganizationMember[]> {
  const res = await apiClient.get<OrganizationMember[]>(`/organizations/${orgId}/members`);
  return res.data;
}

export async function addOrgMemberApi(
  orgId: string,
  payload: { email: string; full_name: string; job_title: string; role_name: string; initial_password?: string }
): Promise<OrganizationMember> {
  const res = await apiClient.post<OrganizationMember>(`/organizations/${orgId}/members`, payload);
  return res.data;
}

export async function updateOrgMemberApi(
  orgId: string,
  userId: string,
  payload: { role_name?: string; status?: string; is_active?: boolean; full_name?: string; job_title?: string }
): Promise<OrganizationMember> {
  const res = await apiClient.patch<OrganizationMember>(`/organizations/${orgId}/members/${userId}`, payload);
  return res.data;
}

export async function removeOrgMemberApi(orgId: string, userId: string): Promise<void> {
  await apiClient.delete(`/organizations/${orgId}/members/${userId}`);
}

export async function fetchAuditLogsApi(
  orgId: string,
  params?: { action?: string; page?: number; page_size?: number }
): Promise<PaginatedAuditLogs> {
  const res = await apiClient.get<PaginatedAuditLogs>(`/organizations/${orgId}/audit-logs`, { params });
  return res.data;
}

// Dashboard & Projects
export async function fetchDashboardSummaryApi(orgId: string): Promise<DashboardSummary> {
  const res = await apiClient.get<DashboardSummary>(`/organizations/${orgId}/dashboard/summary`);
  return res.data;
}

export async function fetchProjectsApi(
  orgId: string,
  params?: {
    q?: string;
    status?: string;
    risk_level?: string;
    methodology?: string;
    sort_by?: string;
    sort_order?: string;
    page?: number;
    page_size?: number;
  }
): Promise<PaginatedProjects> {
  const res = await apiClient.get<PaginatedProjects>(`/organizations/${orgId}/projects`, { params });
  return res.data;
}

export async function fetchProjectApi(orgId: string, projectId: string): Promise<Project> {
  const res = await apiClient.get<Project>(`/organizations/${orgId}/projects/${projectId}`);
  return res.data;
}

export async function createProjectApi(
  orgId: string,
  payload: {
    code: string;
    name: string;
    description: string;
    project_type: string;
    methodology: string;
    planned_start_date: string;
    planned_end_date: string;
    planned_budget: number;
    planned_progress?: number;
    actual_progress?: number;
    previous_release_slip_rate?: number;
  }
): Promise<Project> {
  const res = await apiClient.post<Project>(`/organizations/${orgId}/projects`, payload);
  return res.data;
}

export async function updateProjectApi(
  orgId: string,
  projectId: string,
  payload: Partial<{
    name: string;
    description: string;
    project_type: string;
    methodology: string;
    status: string;
    planned_end_date: string;
    planned_progress: number;
    actual_progress: number;
    planned_budget: number;
    actual_cost_to_date: number;
  }>
): Promise<Project> {
  const res = await apiClient.patch<Project>(`/organizations/${orgId}/projects/${projectId}`, payload);
  return res.data;
}

export async function deleteProjectApi(orgId: string, projectId: string): Promise<void> {
  await apiClient.delete(`/organizations/${orgId}/projects/${projectId}`);
}

export async function fetchProjectMembersApi(orgId: string, projectId: string): Promise<ProjectMember[]> {
  const res = await apiClient.get<ProjectMember[]>(`/organizations/${orgId}/projects/${projectId}/members`);
  return res.data;
}

export async function assignProjectMemberApi(
  orgId: string,
  projectId: string,
  payload: { user_id: string; project_role: string }
): Promise<ProjectMember> {
  const res = await apiClient.post<ProjectMember>(`/organizations/${orgId}/projects/${projectId}/members`, payload);
  return res.data;
}

export async function removeProjectMemberApi(orgId: string, projectId: string, userId: string): Promise<void> {
  await apiClient.delete(`/organizations/${orgId}/projects/${projectId}/members/${userId}`);
}

// Tasks, Dependencies, Sprints, Resources
export async function fetchOrgTasksApi(
  orgId: string,
  params?: { project_id?: string; status?: string; priority?: string; q?: string }
): Promise<TaskItem[]> {
  const res = await apiClient.get<TaskItem[]>(`/organizations/${orgId}/tasks`, { params });
  return res.data;
}

export async function createTaskApi(
  orgId: string,
  projectId: string,
  payload: {
    title: string;
    description?: string;
    sprint_id?: string | null;
    assignee_user_id?: string | null;
    task_type?: string;
    priority: string;
    status?: string;
    story_points: number;
    is_scope_change?: boolean;
    due_date?: string | null;
  }
): Promise<TaskItem> {
  const res = await apiClient.post<TaskItem>(`/organizations/${orgId}/projects/${projectId}/tasks`, payload);
  return res.data;
}

export async function updateTaskApi(
  orgId: string,
  projectId: string,
  taskId: string,
  payload: Partial<{
    title: string;
    description: string;
    sprint_id: string | null;
    assignee_user_id: string | null;
    priority: string;
    status: string;
    story_points: number;
    due_date: string | null;
  }>
): Promise<TaskItem> {
  const res = await apiClient.patch<TaskItem>(
    `/organizations/${orgId}/projects/${projectId}/tasks/${taskId}`,
    payload
  );
  return res.data;
}

export async function deleteTaskApi(orgId: string, projectId: string, taskId: string): Promise<void> {
  await apiClient.delete(`/organizations/${orgId}/projects/${projectId}/tasks/${taskId}`);
}

export async function fetchProjectDependenciesApi(orgId: string, projectId: string): Promise<TaskDependency[]> {
  const res = await apiClient.get<TaskDependency[]>(`/organizations/${orgId}/projects/${projectId}/dependencies`);
  return res.data;
}

export async function createDependencyApi(
  orgId: string,
  projectId: string,
  payload: { blocking_task_id: string; blocked_task_id: string }
): Promise<TaskDependency> {
  const res = await apiClient.post<TaskDependency>(
    `/organizations/${orgId}/projects/${projectId}/dependencies`,
    payload
  );
  return res.data;
}

export async function fetchOrgSprintsApi(orgId: string): Promise<Sprint[]> {
  const res = await apiClient.get<Sprint[]>(`/organizations/${orgId}/sprints`);
  return res.data;
}

export async function createSprintApi(
  orgId: string,
  projectId: string,
  payload: {
    name: string;
    sprint_number: number;
    start_date: string;
    end_date: string;
    planned_points: number;
    completed_points: number;
    status: string;
  }
): Promise<Sprint> {
  const res = await apiClient.post<Sprint>(`/organizations/${orgId}/projects/${projectId}/sprints`, payload);
  return res.data;
}

export async function updateSprintApi(
  orgId: string,
  projectId: string,
  sprintId: string,
  payload: { name?: string; planned_points?: number; completed_points?: number; status?: string }
): Promise<Sprint> {
  const res = await apiClient.patch<Sprint>(
    `/organizations/${orgId}/projects/${projectId}/sprints/${sprintId}`,
    payload
  );
  return res.data;
}

export async function fetchOrgResourcesApi(orgId: string): Promise<ResourceAllocation[]> {
  const res = await apiClient.get<ResourceAllocation[]>(`/organizations/${orgId}/resources`);
  return res.data;
}

export async function createResourceApi(
  orgId: string,
  projectId: string,
  payload: {
    user_id?: string | null;
    member_name: string;
    role_title: string;
    weekly_capacity_hours: number;
    allocated_hours: number;
  }
): Promise<ResourceAllocation> {
  const res = await apiClient.post<ResourceAllocation>(
    `/organizations/${orgId}/projects/${projectId}/resources`,
    payload
  );
  return res.data;
}

export async function updateResourceApi(
  orgId: string,
  projectId: string,
  resourceId: string,
  payload: { role_title?: string; weekly_capacity_hours?: number; allocated_hours?: number }
): Promise<ResourceAllocation> {
  const res = await apiClient.patch<ResourceAllocation>(
    `/organizations/${orgId}/projects/${projectId}/resources/${resourceId}`,
    payload
  );
  return res.data;
}

// Risk Analytics, Predictions, What-If, Alerts, Recommendations, Reports
export async function runPredictionApi(orgId: string, projectId: string): Promise<Prediction> {
  const res = await apiClient.post<Prediction>(`/organizations/${orgId}/projects/${projectId}/predict`);
  return res.data;
}

export async function fetchOrgPredictionsApi(orgId: string): Promise<Prediction[]> {
  const res = await apiClient.get<Prediction[]>(`/organizations/${orgId}/predictions`);
  return res.data;
}

export async function fetchProjectPredictionsApi(orgId: string, projectId: string): Promise<Prediction[]> {
  const res = await apiClient.get<Prediction[]>(`/organizations/${orgId}/projects/${projectId}/predictions`);
  return res.data;
}

export async function fetchProjectRiskTrendApi(orgId: string, projectId: string): Promise<RiskTrendPoint[]> {
  const res = await apiClient.get<RiskTrendPoint[]>(`/organizations/${orgId}/projects/${projectId}/risk-trend`);
  return res.data;
}

export async function simulateWhatIfApi(
  orgId: string,
  projectId: string,
  payload: {
    team_capacity_ratio_delta: number;
    overdue_task_reduction_pct: number;
    blocked_task_reduction_pct: number;
    scope_change_reduction: number;
    sprint_completion_boost: number;
  }
): Promise<WhatIfSimulationResult> {
  const res = await apiClient.post<WhatIfSimulationResult>(
    `/organizations/${orgId}/projects/${projectId}/simulate`,
    payload
  );
  return res.data;
}

export async function fetchAlertsApi(
  orgId: string,
  params?: { status?: string; severity?: string; project_id?: string }
): Promise<AlertItem[]> {
  const res = await apiClient.get<AlertItem[]>(`/organizations/${orgId}/alerts`, { params });
  return res.data;
}

export async function updateAlertApi(
  orgId: string,
  alertId: string,
  payload: { status?: string; assigned_user_id?: string | null }
): Promise<AlertItem> {
  const res = await apiClient.patch<AlertItem>(`/organizations/${orgId}/alerts/${alertId}`, payload);
  return res.data;
}

export async function fetchRecommendationsApi(orgId: string, projectId?: string): Promise<RecommendationItem[]> {
  const path = projectId
    ? `/organizations/${orgId}/projects/${projectId}/recommendations`
    : `/organizations/${orgId}/recommendations`;
  const res = await apiClient.get<RecommendationItem[]>(path);
  return res.data;
}

export async function updateRecommendationApi(
  orgId: string,
  recId: string,
  status: string
): Promise<RecommendationItem> {
  const res = await apiClient.patch<RecommendationItem>(`/organizations/${orgId}/recommendations/${recId}`, { status });
  return res.data;
}

export async function fetchProjectReportJsonApi(orgId: string, projectId: string): Promise<Record<string, unknown>> {
  const res = await apiClient.get<Record<string, unknown>>(`/organizations/${orgId}/reports/projects/${projectId}`, {
    params: { format: "json" },
  });
  return res.data;
}

export async function downloadProjectReportCsvApi(orgId: string, projectId: string): Promise<string> {
  const res = await apiClient.get<string>(`/organizations/${orgId}/reports/projects/${projectId}`, {
    params: { format: "csv", download: true },
    responseType: "text",
  });
  return res.data;
}

// Integrations & Notifications
export async function fetchIntegrationsApi(orgId: string): Promise<IntegrationConfig[]> {
  const res = await apiClient.get<IntegrationConfig[]>(`/organizations/${orgId}/integrations`);
  return res.data;
}

export async function connectJiraApi(
  orgId: string,
  payload: { name: string; base_url: string; project_key: string; auth_mode: "oauth2" | "api_token" }
): Promise<IntegrationConfig> {
  const res = await apiClient.post<IntegrationConfig>(`/organizations/${orgId}/integrations/jira/connect`, payload);
  return res.data;
}

export async function syncJiraApi(orgId: string): Promise<IntegrationConfig> {
  const res = await apiClient.post<IntegrationConfig>(`/organizations/${orgId}/integrations/jira/sync`);
  return res.data;
}

export async function fetchNotificationSettingsApi(orgId: string): Promise<NotificationPreference> {
  const res = await apiClient.get<NotificationPreference>(`/organizations/${orgId}/notifications/settings`);
  return res.data;
}

export async function updateNotificationSettingsApi(
  orgId: string,
  payload: Partial<Pick<NotificationPreference, "in_app_enabled" | "email_enabled" | "min_severity" | "digest_frequency">>
): Promise<NotificationPreference> {
  const res = await apiClient.patch<NotificationPreference>(`/organizations/${orgId}/notifications/settings`, payload);
  return res.data;
}
