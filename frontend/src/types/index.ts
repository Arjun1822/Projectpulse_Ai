export type RoleName =
  | "PLATFORM_ADMIN"
  | "ORGANIZATION_OWNER"
  | "ORGANIZATION_ADMIN"
  | "PROJECT_MANAGER"
  | "TEAM_MEMBER"
  | "VIEWER";

export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export interface User {
  id: string;
  email: string;
  full_name: string;
  job_title: string;
  is_active: boolean;
  is_platform_admin: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface MembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role_name: RoleName;
  status: string;
  permissions: string[];
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: User;
  memberships: MembershipSummary[];
}

export interface CurrentUserResponse {
  user: User;
  memberships: MembershipSummary[];
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  industry: string;
  settings_json: Record<string, unknown>;
  is_active: boolean;
  role_name: RoleName | null;
  permissions: string[];
  created_at: string;
}

export interface RoleDefinition {
  id: string;
  name: RoleName;
  scope: string;
  description: string;
  is_system: boolean;
  permissions: string[];
}

export interface PermissionItem {
  id: string;
  code: string;
  resource: string;
  action: string;
  description: string;
}

export interface OrganizationMember {
  id: string;
  organization_id: string;
  user_id: string;
  email: string;
  full_name: string;
  job_title: string;
  role_name: RoleName;
  status: "active" | "suspended" | "invited";
  user_is_active: boolean;
  joined_at: string;
}

export interface AuditLog {
  id: string;
  organization_id: string | null;
  actor_user_id: string | null;
  actor_email: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details_json: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

export interface PaginatedAuditLogs {
  items: AuditLog[];
  total: number;
  page: number;
  page_size: number;
}

export interface Project {
  id: string;
  organization_id: string;
  owner_user_id: string | null;
  code: string;
  name: string;
  description: string;
  project_type: string;
  methodology: string;
  status: string;
  planned_start_date: string;
  planned_end_date: string;
  actual_end_date: string | null;
  planned_progress: number;
  actual_progress: number;
  planned_budget: number;
  actual_cost_to_date: number;
  previous_release_slip_rate: number;
  latest_risk_score: number | null;
  latest_risk_level: RiskLevel | null;
  open_tasks_count: number;
  overdue_tasks_count: number;
  created_at: string;
  updated_at: string;
}

export interface PaginatedProjects {
  items: Project[];
  total: number;
  page: number;
  page_size: number;
}

export interface ProjectMember {
  id: string;
  project_id: string;
  user_id: string;
  email: string;
  full_name: string;
  project_role: string;
  created_at: string;
}

export interface Sprint {
  id: string;
  organization_id: string;
  project_id: string;
  name: string;
  sprint_number: number;
  start_date: string;
  end_date: string;
  planned_points: number;
  completed_points: number;
  status: string;
  created_at: string;
}

export interface ResourceAllocation {
  id: string;
  organization_id: string;
  project_id: string;
  user_id: string | null;
  member_name: string;
  role_title: string;
  weekly_capacity_hours: number;
  allocated_hours: number;
  utilization_pct: number;
  created_at: string;
}

export interface TaskItem {
  id: string;
  organization_id: string;
  project_id: string;
  sprint_id: string | null;
  assignee_user_id: string | null;
  assignee_name: string | null;
  title: string;
  description: string;
  task_type: string;
  priority: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | string;
  status: "TODO" | "IN_PROGRESS" | "IN_REVIEW" | "BLOCKED" | "DONE" | string;
  story_points: number;
  is_scope_change: boolean;
  due_date: string | null;
  completed_at: string | null;
  reopened_count: number;
  reassignment_count: number;
  is_overdue: boolean;
  created_at: string;
  updated_at: string;
}

export interface TaskDependency {
  id: string;
  project_id: string;
  blocking_task_id: string;
  blocked_task_id: string;
  created_at: string;
  resolved_at: string | null;
}

export interface RiskFactor {
  feature_name: string;
  feature_value: number;
  contribution_score: number;
  direction: "positive" | "negative" | string;
  explanation: string;
}

export interface Prediction {
  id: string;
  project_id: string;
  delay_probability: number;
  risk_score: number;
  risk_level: RiskLevel;
  predicted_delay: boolean;
  model_version: string;
  is_ml_model: boolean;
  data_freshness: string;
  prediction_status: string;
  risk_drivers: RiskFactor[];
  created_at: string;
}

export interface RiskTrendPoint {
  prediction_id: string;
  timestamp: string;
  risk_score: number;
  delay_probability: number;
  risk_level: RiskLevel;
}

export interface AlertItem {
  id: string;
  organization_id: string;
  project_id: string;
  project_name: string | null;
  prediction_id: string | null;
  alert_type: string;
  rule_code: string;
  severity: RiskLevel;
  title: string;
  description: string;
  status: "OPEN" | "ACKNOWLEDGED" | "RESOLVED";
  assigned_user_id: string | null;
  acknowledged_at: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface RecommendationItem {
  id: string;
  project_id: string;
  prediction_id: string | null;
  risk_factor: string;
  explanation: string;
  suggested_action: string;
  priority: RiskLevel | string;
  status: "OPEN" | "IN_PROGRESS" | "COMPLETED" | "DISMISSED";
  follow_up_date: string | null;
  created_at: string;
}

export interface WhatIfSimulationResult {
  project_id: string;
  hypothetical_disclaimer: string;
  original_risk_score: number;
  simulated_risk_score: number;
  risk_delta: number;
  original_risk_level: RiskLevel;
  simulated_risk_level: RiskLevel;
  modified_assumptions: Record<string, unknown>;
  simulated_drivers: RiskFactor[];
}

export interface DashboardSummary {
  total_projects: number;
  active_projects: number;
  on_time_projects: number;
  delayed_projects: number;
  high_risk_projects: number;
  critical_risk_projects: number;
  average_risk_score: number;
  overdue_tasks: number;
  active_alerts: number;
  risk_distribution: Array<{ level: RiskLevel; count: number }>;
  health_trends: Array<{ date: string; avg_risk_score: number; assessments: number }>;
  recent_alerts: AlertItem[];
  upcoming_deadlines: Project[];
  portfolio: Project[];
}

export interface IntegrationConfig {
  id: string;
  organization_id: string;
  provider: string;
  name: string;
  base_url: string;
  project_key: string;
  auth_mode: "oauth2" | "api_token";
  status: string;
  last_sync_at: string | null;
  last_sync_status: string | null;
  created_at: string;
}

export interface NotificationPreference {
  id: string;
  organization_id: string;
  user_id: string;
  in_app_enabled: boolean;
  email_enabled: boolean;
  min_severity: RiskLevel;
  digest_frequency: "IMMEDIATE" | "DAILY" | "WEEKLY";
  updated_at: string;
}
