import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import App from "../App";
import * as api from "../services/api";
import { DEMO_DASHBOARD, DEMO_PROJECTS, DEMO_ROLES } from "../data/demoData";
import type { RoleName } from "../types";

function mockAuthenticatedSession(roleName: RoleName) {
  const roleDef = DEMO_ROLES.find((r) => r.name === roleName)!;
  window.sessionStorage.setItem("pp_session_access_token", "fake-jwt-access");
  window.sessionStorage.setItem("pp_session_refresh_token", "fake-jwt-refresh");

  const org1 = {
    id: "org-alpha",
    name: "Alpha Engineering",
    slug: "alpha",
    industry: "Cloud",
    settings_json: {},
    is_active: true,
    role_name: roleName,
    permissions: roleDef.permissions,
    created_at: "2026-11-01T00:00:00Z",
  };
  const org2 = {
    id: "org-beta",
    name: "Beta Platform",
    slug: "beta",
    industry: "FinTech",
    settings_json: {},
    is_active: true,
    role_name: roleName,
    permissions: roleDef.permissions,
    created_at: "2026-11-01T00:00:00Z",
  };

  vi.spyOn(api, "fetchCurrentUserApi").mockResolvedValue({
    user: {
      id: "user-1",
      email: "user@alpha.dev",
      full_name: "Test Persona",
      job_title: roleName,
      is_active: true,
      is_platform_admin: roleName === "PLATFORM_ADMIN",
      last_login_at: null,
      created_at: "2026-11-01T00:00:00Z",
    },
    memberships: [
      {
        organization_id: org1.id,
        organization_name: org1.name,
        organization_slug: org1.slug,
        role_name: roleName,
        status: "active",
        permissions: roleDef.permissions,
      },
      {
        organization_id: org2.id,
        organization_name: org2.name,
        organization_slug: org2.slug,
        role_name: roleName,
        status: "active",
        permissions: roleDef.permissions,
      },
    ],
  });
  vi.spyOn(api, "fetchOrganizationsApi").mockResolvedValue([org1, org2]);
  vi.spyOn(api, "fetchAlertsApi").mockResolvedValue([]);
  return vi.spyOn(api, "fetchDashboardSummaryApi").mockResolvedValue(DEMO_DASHBOARD);
}

describe("RBAC Navigation, Permission Guards & Org Switcher", () => {
  afterEach(() => {
    window.sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("hides admin nav & create controls for VIEWER and blocks direct protected URL access", async () => {
    mockAuthenticatedSession("VIEWER");
    window.history.pushState({}, "", "/dashboard");
    render(<App />);

    expect(await screen.findByRole("heading", { name: /Portfolio Executive Dashboard/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Audit Logs/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Roles & Permissions/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /What-If Simulator/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /New Project/i })).not.toBeInTheDocument();

    cleanup();
    window.history.pushState({}, "", "/admin/users");
    render(<App />);
    expect(await screen.findByRole("heading", { name: /403 · Access Restricted/i })).toBeInTheDocument();

    // Verify VIEWER has strictly read-only project UI and cannot create, edit, or delete projects
    vi.spyOn(api, "fetchProjectsApi").mockResolvedValue({
      items: DEMO_PROJECTS,
      total: DEMO_PROJECTS.length,
      page: 1,
      page_size: 20,
    });
    cleanup();
    window.history.pushState({}, "", "/projects");
    render(<App />);
    expect(await screen.findByText(/Payment Gateway v3 Migration/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Create Project/i })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Edit Payment Gateway v3 Migration/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Delete Payment Gateway v3 Migration/i)).not.toBeInTheDocument();

    cleanup();
    window.history.pushState({}, "", "/projects/new");
    render(<App />);
    expect(await screen.findByRole("heading", { name: /403 · Access Restricted/i })).toBeInTheDocument();

    cleanup();
    window.history.pushState({}, "", "/projects/demo-proj-1/edit");
    render(<App />);
    expect(await screen.findByRole("heading", { name: /403 · Access Restricted/i })).toBeInTheDocument();
  });

  it("exposes admin links and switches active organization cleanly for ORGANIZATION_OWNER", async () => {
    const dashSpy = mockAuthenticatedSession("ORGANIZATION_OWNER");
    window.history.pushState({}, "", "/dashboard");
    render(<App />);

    expect(await screen.findByRole("link", { name: /Audit Logs/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Roles & Permissions/i })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /New Project/i })).toBeInTheDocument();

    const orgSelect = screen.getByLabelText(/Select organization/i);
    fireEvent.change(orgSelect, { target: { value: "org-beta" } });

    await waitFor(() => {
      expect(dashSpy).toHaveBeenCalledWith("org-beta");
    });
  });
});
