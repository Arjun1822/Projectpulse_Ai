import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { AppShell } from "../layouts/AppShell";
import { LoginPage } from "../pages/auth/LoginPage";
import { RegisterPage } from "../pages/auth/RegisterPage";
import { ForgotPasswordPage } from "../pages/auth/ForgotPasswordPage";
import { ResetPasswordPage } from "../pages/auth/ResetPasswordPage";
import { UnauthorizedPage } from "../pages/auth/UnauthorizedPage";
import { ProfilePage } from "../pages/auth/ProfilePage";
import { DashboardPage } from "../pages/DashboardPage";
import { ProjectsPage } from "../pages/ProjectsPage";
import { ProjectFormPage } from "../pages/ProjectFormPage";
import { ProjectDetailPage } from "../pages/ProjectDetailPage";
import { TasksPage } from "../pages/TasksPage";
import { SprintsPage } from "../pages/SprintsPage";
import { ResourcesPage } from "../pages/ResourcesPage";
import { RiskAnalyticsPage } from "../pages/RiskAnalyticsPage";
import { PredictionsPage } from "../pages/PredictionsPage";
import { AlertsPage } from "../pages/AlertsPage";
import { RecommendationsPage } from "../pages/RecommendationsPage";
import { WhatIfSimulationPage } from "../pages/WhatIfSimulationPage";
import { ReportsPage } from "../pages/ReportsPage";
import { IntegrationsPage } from "../pages/IntegrationsPage";
import { TeamsPage } from "../pages/TeamsPage";
import { OrganizationSettingsPage } from "../pages/OrganizationSettingsPage";
import { UsersPage } from "../pages/UsersPage";
import { RolesPermissionsPage } from "../pages/RolesPermissionsPage";
import { AuditLogsPage } from "../pages/AuditLogsPage";
import { NotificationSettingsPage } from "../pages/NotificationSettingsPage";
import { SystemHealthPage } from "../pages/SystemHealthPage";

export function AppRouter() {
  return (
    <Routes>
      {/* Public Auth & System Diagnostics */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/system-health" element={<SystemHealthPage />} />

      {/* Authenticated App Shell with Permission-Guarded Routes */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />
          <Route path="/profile" element={<ProfilePage />} />

          <Route element={<ProtectedRoute requiredPermission="projects:read" />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
            <Route path="/sprints" element={<SprintsPage />} />
            <Route path="/resources" element={<ResourcesPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="projects:create" />}>
            <Route path="/projects/new" element={<ProjectFormPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="projects:update" />}>
            <Route path="/projects/:projectId/edit" element={<ProjectFormPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="tasks:read" />}>
            <Route path="/tasks" element={<TasksPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="risks:read" />}>
            <Route path="/risk-analytics" element={<RiskAnalyticsPage />} />
            <Route path="/predictions" element={<PredictionsPage />} />
            <Route path="/recommendations" element={<RecommendationsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="risks:predict" />}>
            <Route path="/what-if" element={<WhatIfSimulationPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="alerts:read" />}>
            <Route path="/alerts" element={<AlertsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="reports:read" />}>
            <Route path="/reports" element={<ReportsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="users:read" />}>
            <Route path="/teams" element={<TeamsPage />} />
            <Route path="/admin/users" element={<UsersPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="integrations:read" />}>
            <Route path="/integrations" element={<IntegrationsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="organization:read" />}>
            <Route path="/settings/notifications" element={<NotificationSettingsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="organization:update" />}>
            <Route path="/settings/organization" element={<OrganizationSettingsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="roles:read" />}>
            <Route path="/admin/roles" element={<RolesPermissionsPage />} />
          </Route>

          <Route element={<ProtectedRoute requiredPermission="audit_logs:read" />}>
            <Route path="/admin/audit-logs" element={<AuditLogsPage />} />
          </Route>
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
