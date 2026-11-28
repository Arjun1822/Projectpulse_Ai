# ProjectPulse AI — Frontend Implementation

## 1. Technology Stack

Configured in [frontend/package.json](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/package.json):
- **React 18** + **TypeScript** + **Vite 6** + **Tailwind CSS 3** (`darkMode: "class"`)
- **React Router v6** (`BrowserRouter`, route guards via [ProtectedRoute.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/components/ProtectedRoute.tsx))
- **TanStack Query v5** (`@tanstack/react-query`) for server caching and invalidation
- **React Hook Form + Zod** (`@hookform/resolvers/zod`) for validated forms
- **Recharts** for Risk Distribution, Health Trends, and Risk Factor Contribution charts
- **Lucide React** for UI icons and **Axios** for authenticated HTTP calls with refresh-token retry

---

## 2. Application Architecture & Pages

### Authentication & Access Control Pages
- [LoginPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/auth/LoginPage.tsx) (`/login`) — Zod-validated credential sign-in, expiration notice banner, and optional opt-in Demo Mode button.
- [RegisterPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/auth/RegisterPage.tsx) (`/register`) — Provisions new user + organization tenant as `ORGANIZATION_OWNER`.
- [ForgotPasswordPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/auth/ForgotPasswordPage.tsx) (`/forgot-password`) — Requests a single-use expiring password reset token (displays `reset_token_preview` in local debug mode).
- [ResetPasswordPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/auth/ResetPasswordPage.tsx) (`/reset-password`) — Consumes token to update password hash and revoke old refresh tokens.
- [UnauthorizedPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/auth/UnauthorizedPage.tsx) (`/unauthorized`) — Displays role and missing permission diagnostics for HTTP 403 / route denial.
- [ProfilePage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/auth/ProfilePage.tsx) (`/profile`) — Profile editor, organization membership list, and effective permission badges.

### Layout, Navigation & Reusable UI
- [AppShell.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/layouts/AppShell.tsx) — Responsive fixed sidebar & mobile drawer, permission-filtered navigation groups, dynamic breadcrumbs, active Organization Selector, Dark/Light theme switcher, Alert notifications popover, and User menu.
- [Can.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/components/Can.tsx) — Permission-aware UI visibility helper wrapping action buttons (`New Project`, `Acknowledge`, `Export CSV`, etc.).
- [AsyncStates.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/components/AsyncStates.tsx) — Standardized `LoadingState`, `ErrorState` (with retry callback), and `EmptyState`.
- [StatusBadge.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/components/StatusBadge.tsx) & [RiskCharts.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/components/RiskCharts.tsx).

### Domain & RBAC Administration Pages
- [DashboardPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/DashboardPage.tsx) (`/dashboard`)
- [ProjectsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/ProjectsPage.tsx) (`/projects`)
- [ProjectFormPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/ProjectFormPage.tsx) (`/projects/new`, `/projects/:projectId/edit`)
- [ProjectDetailPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/ProjectDetailPage.tsx) (`/projects/:projectId`)
- [TasksPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/TasksPage.tsx) (`/tasks`)
- [SprintsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/SprintsPage.tsx) (`/sprints`)
- [ResourcesPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/ResourcesPage.tsx) (`/resources`)
- [RiskAnalyticsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/RiskAnalyticsPage.tsx) (`/risk-analytics`)
- [PredictionsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/PredictionsPage.tsx) (`/predictions`)
- [AlertsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/AlertsPage.tsx) (`/alerts`)
- [RecommendationsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/RecommendationsPage.tsx) (`/recommendations`)
- [WhatIfSimulationPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/WhatIfSimulationPage.tsx) (`/what-if`)
- [ReportsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/ReportsPage.tsx) (`/reports`)
- [TeamsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/TeamsPage.tsx) (`/teams`)
- [IntegrationsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/IntegrationsPage.tsx) (`/integrations`)
- [NotificationSettingsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/NotificationSettingsPage.tsx) (`/settings/notifications`)
- [OrganizationSettingsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/OrganizationSettingsPage.tsx) (`/settings/organization`)
- [UsersPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/UsersPage.tsx) (`/admin/users`)
- [RolesPermissionsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/RolesPermissionsPage.tsx) (`/admin/roles`)
- [AuditLogsPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/AuditLogsPage.tsx) (`/admin/audit-logs`)
- [SystemHealthPage.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/pages/SystemHealthPage.tsx) (`/system-health`)
