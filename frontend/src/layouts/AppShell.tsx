import React, { useMemo, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Building2,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  Cpu,
  FileBarChart2,
  FolderKanban,
  Gauge,
  History,
  KeyRound,
  Layers,
  LayoutDashboard,
  Lightbulb,
  Link2,
  LogOut,
  Menu,
  Moon,
  ScrollText,
  Settings,
  SlidersHorizontal,
  Sun,
  UserCheck,
  UserCircle2,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { fetchAlertsApi } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string;
}

interface NavGroup {
  section: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    section: "Portfolio",
    items: [
      { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard, permission: "projects:read" },
      { label: "Projects", to: "/projects", icon: FolderKanban, permission: "projects:read" },
      { label: "Tasks & Deps", to: "/tasks", icon: CheckSquare, permission: "tasks:read" },
      { label: "Sprints", to: "/sprints", icon: Layers, permission: "projects:read" },
      { label: "Resources", to: "/resources", icon: Cpu, permission: "projects:read" },
    ],
  },
  {
    section: "AI Risk & Insights",
    items: [
      { label: "Risk Analytics", to: "/risk-analytics", icon: BarChart3, permission: "risks:read" },
      { label: "Predictions", to: "/predictions", icon: History, permission: "risks:read" },
      { label: "Alerts", to: "/alerts", icon: AlertTriangle, permission: "alerts:read" },
      { label: "Recommendations", to: "/recommendations", icon: Lightbulb, permission: "risks:read" },
      { label: "What-If Simulator", to: "/what-if", icon: SlidersHorizontal, permission: "risks:predict" },
      { label: "Reports & Export", to: "/reports", icon: FileBarChart2, permission: "reports:read" },
    ],
  },
  {
    section: "Workspace & RBAC",
    items: [
      { label: "Teams", to: "/teams", icon: UserCheck, permission: "users:read" },
      { label: "Jira Integrations", to: "/integrations", icon: Link2, permission: "integrations:read" },
      { label: "Notifications", to: "/settings/notifications", icon: Bell, permission: "organization:read" },
      { label: "Org Settings", to: "/settings/organization", icon: Settings, permission: "organization:update" },
      { label: "Users", to: "/admin/users", icon: Users, permission: "users:read" },
      { label: "Roles & Permissions", to: "/admin/roles", icon: KeyRound, permission: "roles:read" },
      { label: "Audit Logs", to: "/admin/audit-logs", icon: ScrollText, permission: "audit_logs:read" },
    ],
  },
];

const ROUTE_TITLES: Record<string, string> = {
  dashboard: "Executive Dashboard",
  projects: "Projects",
  new: "Create Project",
  edit: "Edit Project",
  tasks: "Tasks & Dependencies",
  sprints: "Sprint Execution",
  resources: "Resource Capacity",
  "risk-analytics": "Risk Analytics",
  predictions: "Prediction History",
  alerts: "Early Warning Alerts",
  recommendations: "Mitigation Recommendations",
  "what-if": "What-If Simulator",
  reports: "Reports & Export",
  teams: "Team Assignments",
  integrations: "Jira Integrations",
  settings: "Settings",
  notifications: "Notification Preferences",
  organization: "Organization Settings",
  admin: "Administration",
  users: "User Management",
  roles: "Roles & Permissions",
  "audit-logs": "Audit Logs",
  profile: "Account Profile",
  unauthorized: "Access Denied",
};

export function AppShell() {
  const {
    user,
    organizations,
    activeOrganizationId,
    activeOrganization,
    currentRole,
    hasPermission,
    switchOrganization,
    logout,
  } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);

  const canReadAlerts = hasPermission("alerts:read");
  const alertsQuery = useQuery({
    queryKey: ["nav-alerts", activeOrganizationId],
    queryFn: async () => {
      if (!activeOrganizationId || !canReadAlerts) return [];
      return fetchAlertsApi(activeOrganizationId, { status: "OPEN" });
    },
    enabled: Boolean(activeOrganizationId && canReadAlerts),
    refetchInterval: 30000,
  });

  const openAlerts = (alertsQuery.data || []).filter((a) => a.status !== "RESOLVED");

  const visibleGroups = useMemo(
    () =>
      NAV_GROUPS.map((group) => ({
        ...group,
        items: group.items.filter((item) => !item.permission || hasPermission(item.permission)),
      })).filter((group) => group.items.length > 0),
    [hasPermission]
  );

  const breadcrumbs = useMemo(() => {
    const parts = location.pathname.split("/").filter(Boolean);
    return parts.map((part, idx) => {
      const path = "/" + parts.slice(0, idx + 1).join("/");
      const label = ROUTE_TITLES[part] || (part.length > 16 ? "Detail" : part.replace(/-/g, " "));
      return { path, label };
    });
  }, [location.pathname]);

  const handleOrgChange = (nextOrgId: string) => {
    switchOrganization(nextOrgId);
    void queryClient.invalidateQueries();
  };

  const handleLogout = async () => {
    setUserMenuOpen(false);
    await logout();
    navigate("/login", { replace: true });
  };

  const renderSidebarLinks = (onNavigate?: () => void) => (
    <nav aria-label="Primary navigation" className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
      {visibleGroups.map((group) => (
        <div key={group.section}>
          <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
            {group.section}
          </p>
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                        isActive
                          ? "bg-blue-600 text-white shadow-sm"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                      }`
                    }
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </span>
                    {item.to === "/alerts" && openAlerts.length > 0 && (
                      <span className="rounded-full bg-rose-500 px-1.5 py-0.5 text-[10px] font-bold text-white">
                        {openAlerts.length}
                      </span>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex dark:border-slate-800 dark:bg-slate-900">
        <div className="flex h-16 items-center gap-2.5 border-b border-slate-200 px-5 dark:border-slate-800">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
            <Gauge className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight">ProjectPulse AI</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">Delay Risk Intelligence</p>
          </div>
        </div>
        {renderSidebarLinks()}
        <div className="border-t border-slate-200 p-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <div className="flex items-center gap-2">
            <Activity className="h-3.5 w-3.5 text-emerald-500" />
            <span>Model: baseline-heuristic-0.1.0</span>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex w-72 flex-col bg-white dark:bg-slate-900">
            <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Gauge className="h-5 w-5 text-blue-600" />
                <span className="font-bold">ProjectPulse AI</span>
              </div>
              <button
                type="button"
                aria-label="Close navigation drawer"
                onClick={() => setMobileNavOpen(false)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderSidebarLinks(() => setMobileNavOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6 dark:border-slate-800 dark:bg-slate-900/95">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>

            <nav aria-label="Breadcrumb" className="hidden items-center gap-1.5 text-sm sm:flex">
              <Link to="/dashboard" className="font-medium text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white">
                Workspace
              </Link>
              {breadcrumbs.map((crumb, i) => (
                <React.Fragment key={crumb.path}>
                  <ChevronRight className="h-4 w-4 text-slate-400" />
                  <Link
                    to={crumb.path}
                    className={
                      i === breadcrumbs.length - 1
                        ? "truncate font-semibold text-slate-900 dark:text-white"
                        : "truncate text-slate-500 hover:text-slate-800 dark:text-slate-400"
                    }
                  >
                    {crumb.label}
                  </Link>
                </React.Fragment>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Organization Selector */}
            <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800">
              <Building2 className="h-4 w-4 text-slate-500 dark:text-slate-400" />
              <select
                aria-label="Select organization"
                value={activeOrganization?.id || ""}
                onChange={(e) => handleOrgChange(e.target.value)}
                className="max-w-[160px] truncate bg-transparent text-xs font-semibold text-slate-800 focus:outline-none dark:text-slate-100"
              >
                {organizations.map((org) => (
                  <option key={org.id} value={org.id} className="dark:bg-slate-900">
                    {org.name}
                  </option>
                ))}
              </select>
            </div>

            {currentRole && (
              <span className="hidden rounded-md bg-slate-100 px-2 py-1 text-[11px] font-semibold text-slate-700 md:inline-block dark:bg-slate-800 dark:text-slate-300">
                {currentRole}
              </span>
            )}

            {/* Theme toggle */}
            <button
              type="button"
              aria-label="Toggle color theme"
              onClick={toggleTheme}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* Notifications popover */}
            {canReadAlerts && (
              <div className="relative">
                <button
                  type="button"
                  aria-label="Toggle alerts notifications"
                  onClick={() => {
                    setNotifOpen((p) => !p);
                    setUserMenuOpen(false);
                  }}
                  className="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <Bell className="h-4 w-4" />
                  {openAlerts.length > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-rose-600 text-[10px] font-bold text-white">
                      {openAlerts.length}
                    </span>
                  )}
                </button>
                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl dark:border-slate-700 dark:bg-slate-900">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Active Early Warnings ({openAlerts.length})
                      </span>
                      <Link
                        to="/alerts"
                        onClick={() => setNotifOpen(false)}
                        className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
                      >
                        View all
                      </Link>
                    </div>
                    {openAlerts.length === 0 ? (
                      <p className="py-4 text-center text-xs text-slate-500">No open early warning alerts.</p>
                    ) : (
                      <ul className="max-h-64 space-y-2 overflow-y-auto">
                        {openAlerts.slice(0, 5).map((a) => (
                          <li key={a.id} className="rounded-lg border border-slate-100 p-2 text-xs dark:border-slate-800">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold text-slate-800 dark:text-slate-100">{a.title}</span>
                              <StatusBadge value={a.severity} />
                            </div>
                            <p className="mt-1 line-clamp-2 text-slate-500 dark:text-slate-400">{a.description}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* User Profile Dropdown */}
            <div className="relative">
              <button
                type="button"
                aria-label="User account menu"
                onClick={() => {
                  setUserMenuOpen((p) => !p);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg border border-slate-200 px-2.5 py-1.5 text-left hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <UserCircle2 className="h-5 w-5 text-blue-600 dark:text-blue-400" />
                <div className="hidden text-xs sm:block">
                  <p className="max-w-[120px] truncate font-semibold">{user?.full_name}</p>
                  <p className="max-w-[120px] truncate text-[10px] text-slate-500">{user?.email}</p>
                </div>
                <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
              </button>
              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-700 dark:bg-slate-900">
                  <div className="border-b border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                    <p className="font-semibold text-slate-900 dark:text-white">{user?.full_name}</p>
                    <p className="text-slate-500">{currentRole || "Member"}</p>
                  </div>
                  <Link
                    to="/profile"
                    onClick={() => setUserMenuOpen(false)}
                    className="mt-1 flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    <UserCircle2 className="h-4 w-4" />
                    Account Profile
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40"
                  >
                    <LogOut className="h-4 w-4" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
