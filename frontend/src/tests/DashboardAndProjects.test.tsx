import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import App from "../App";
import * as api from "../services/api";
import { DEMO_DASHBOARD, DEMO_PROJECTS, DEMO_ROLES } from "../data/demoData";

function setupOwnerSession() {
  const ownerPerms = DEMO_ROLES.find((r) => r.name === "ORGANIZATION_OWNER")!.permissions;
  window.sessionStorage.setItem("pp_session_access_token", "owner-jwt");
  window.sessionStorage.setItem("pp_session_refresh_token", "owner-refresh");

  vi.spyOn(api, "fetchCurrentUserApi").mockResolvedValue({
    user: {
      id: "owner-1",
      email: "owner@acme.dev",
      full_name: "Elena Owner",
      job_title: "CTO",
      is_active: true,
      is_platform_admin: false,
      last_login_at: null,
      created_at: "2026-11-01T00:00:00Z",
    },
    memberships: [
      {
        organization_id: "org-1",
        organization_name: "Acme Cloud",
        organization_slug: "acme",
        role_name: "ORGANIZATION_OWNER",
        status: "active",
        permissions: ownerPerms,
      },
    ],
  });
  vi.spyOn(api, "fetchOrganizationsApi").mockResolvedValue([
    {
      id: "org-1",
      name: "Acme Cloud",
      slug: "acme",
      industry: "SaaS",
      settings_json: {},
      is_active: true,
      role_name: "ORGANIZATION_OWNER",
      permissions: ownerPerms,
      created_at: "2026-11-01T00:00:00Z",
    },
  ]);
  vi.spyOn(api, "fetchAlertsApi").mockResolvedValue([]);
}

describe("Dashboard API States & Project Creation/Filtering", () => {
  afterEach(() => {
    window.sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders error alert on dashboard API failure and recovers on retry", async () => {
    setupOwnerSession();
    const dashSpy = vi
      .spyOn(api, "fetchDashboardSummaryApi")
      .mockRejectedValue(new Error("MySQL timeout"));

    window.history.pushState({}, "", "/dashboard");
    render(<App />);

    const alert = await screen.findByRole("alert", {}, { timeout: 6000 });
    expect(alert).toHaveTextContent(/MySQL timeout/i);

    dashSpy.mockResolvedValue(DEMO_DASHBOARD);
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));

    await waitFor(() => {
      expect(screen.getAllByText(/Payment Gateway v3 Migration/i).length).toBeGreaterThanOrEqual(1);
    });
  });

  it("lists projects and submits new project creation form", async () => {
    setupOwnerSession();
    vi.spyOn(api, "fetchProjectsApi").mockResolvedValue({
      items: DEMO_PROJECTS,
      total: DEMO_PROJECTS.length,
      page: 1,
      page_size: 20,
    });
    const createSpy = vi.spyOn(api, "createProjectApi").mockResolvedValue({
      ...DEMO_PROJECTS[0],
      id: "proj-new-99",
      code: "NEW-SVC",
      name: "Billing Service v2",
    });
    vi.spyOn(api, "fetchProjectApi").mockResolvedValue({
      ...DEMO_PROJECTS[0],
      id: "proj-new-99",
      code: "NEW-SVC",
      name: "Billing Service v2",
    });
    vi.spyOn(api, "fetchProjectPredictionsApi").mockResolvedValue([]);
    vi.spyOn(api, "fetchOrgTasksApi").mockResolvedValue([]);
    vi.spyOn(api, "fetchRecommendationsApi").mockResolvedValue([]);
    vi.spyOn(api, "fetchProjectMembersApi").mockResolvedValue([]);
    vi.spyOn(api, "fetchOrgMembersApi").mockResolvedValue([]);

    window.history.pushState({}, "", "/projects");
    render(<App />);

    expect(await screen.findByText(/Payment Gateway v3 Migration/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: /Create Project/i }));

    expect(await screen.findByRole("heading", { name: /Create New Project/i })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Project Code/i), { target: { value: "NEW-SVC" } });
    fireEvent.change(screen.getByLabelText(/Project Name/i), { target: { value: "Billing Service v2" } });
    fireEvent.click(screen.getByRole("button", { name: /Create Project/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("heading", { name: /Billing Service v2/i })).toBeInTheDocument();
    });
  });
});
