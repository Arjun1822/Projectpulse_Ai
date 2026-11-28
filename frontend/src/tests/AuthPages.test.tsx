import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import App from "../App";
import * as api from "../services/api";
import { DEMO_DASHBOARD, DEMO_ROLES } from "../data/demoData";
import type { RoleName } from "../types";

const FIVE_DEMO_ACCOUNTS: Array<{ email: string; role: RoleName }> = [
  { email: "owner@projectpulse.local", role: "ORGANIZATION_OWNER" },
  { email: "admin@projectpulse.local", role: "ORGANIZATION_ADMIN" },
  { email: "pm@projectpulse.local", role: "PROJECT_MANAGER" },
  { email: "member@projectpulse.local", role: "TEAM_MEMBER" },
  { email: "viewer@projectpulse.local", role: "VIEWER" },
];

describe("Authentication Pages & Development Demo Accounts", () => {
  afterEach(() => {
    window.sessionStorage.clear();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("validates login inputs, submits via loginApi, and hydrates authoritative backend permissions", async () => {
    vi.spyOn(api, "fetchDemoStatusApi").mockResolvedValue({ enabled: false });
    const loginSpy = vi.spyOn(api, "loginApi").mockResolvedValue({
      access_token: "acc-123",
      refresh_token: "ref-123",
      token_type: "bearer",
      expires_in_seconds: 1800,
      user: {
        id: "u1",
        email: "pm@acme.dev",
        full_name: "Priya Manager",
        job_title: "PM",
        is_active: true,
        is_platform_admin: false,
        last_login_at: null,
        created_at: "2026-11-01T00:00:00Z",
      },
      memberships: [
        {
          organization_id: "org-1",
          organization_name: "Acme Corp",
          organization_slug: "acme",
          role_name: "PROJECT_MANAGER",
          status: "active",
          permissions: ["organization:read", "projects:read", "risks:read", "alerts:read"],
        },
      ],
    });
    const meSpy = vi.spyOn(api, "fetchCurrentUserApi").mockResolvedValue({
      user: {
        id: "u1",
        email: "pm@acme.dev",
        full_name: "Priya Manager",
        job_title: "PM",
        is_active: true,
        is_platform_admin: false,
        last_login_at: null,
        created_at: "2026-11-01T00:00:00Z",
      },
      memberships: [
        {
          organization_id: "org-1",
          organization_name: "Acme Corp",
          organization_slug: "acme",
          role_name: "PROJECT_MANAGER",
          status: "active",
          permissions: ["organization:read", "projects:read", "risks:read", "alerts:read"],
        },
      ],
    });
    vi.spyOn(api, "fetchOrganizationsApi").mockResolvedValue([
      {
        id: "org-1",
        name: "Acme Corp",
        slug: "acme",
        industry: "Software",
        settings_json: {},
        is_active: true,
        role_name: "PROJECT_MANAGER",
        permissions: ["organization:read", "projects:read", "risks:read", "alerts:read"],
        created_at: "2026-11-01T00:00:00Z",
      },
    ]);
    vi.spyOn(api, "fetchAlertsApi").mockResolvedValue([]);
    vi.spyOn(api, "fetchDashboardSummaryApi").mockResolvedValue({
      ...DEMO_DASHBOARD,
      total_projects: 1,
    });

    window.history.pushState({}, "", "/login");
    render(<App />);

    // Normal login works cleanly even when demo mode is disabled
    expect(screen.queryByRole("button", { name: /Development Demo Accounts/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));
    expect(await screen.findByText(/Enter a valid email address/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Work Email/i), { target: { value: "pm@acme.dev" } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: "Pass12345!" } });
    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledWith({ email: "pm@acme.dev", password: "Pass12345!" });
      expect(meSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("heading", { name: /Portfolio Executive Dashboard/i })).toBeInTheDocument();
    });
  });

  it("enforces password confirmation on registration", async () => {
    window.history.pushState({}, "", "/register");
    render(<App />);

    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: "Alice Owner" } });
    fireEvent.change(screen.getByLabelText(/Work Email/i), { target: { value: "alice@acme.dev" } });
    fireEvent.change(screen.getByLabelText(/Organization Name/i), { target: { value: "Acme Labs" } });
    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: "Password123!" } });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), { target: { value: "Different123!" } });
    fireEvent.click(screen.getByRole("button", { name: /Create Account & Workspace/i }));

    expect(await screen.findByText(/Passwords do not match/i)).toBeInTheDocument();
  });

  it("hides Development Demo Accounts when disabled by env or server", async () => {
    vi.stubEnv("VITE_ENABLE_DEMO_ACCOUNTS", "false");
    const statusSpy = vi.spyOn(api, "fetchDemoStatusApi").mockResolvedValue({ enabled: true });

    window.history.pushState({}, "", "/login");
    render(<App />);

    expect(screen.getByRole("button", { name: /^Sign In$/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Development Demo Accounts/i })).not.toBeInTheDocument();
    expect(statusSpy).not.toHaveBeenCalled();

    cleanup();
    vi.stubEnv("VITE_ENABLE_DEMO_ACCOUNTS", "true");
    vi.spyOn(api, "fetchDemoStatusApi").mockResolvedValue({ enabled: false });

    render(<App />);
    await waitFor(() => expect(api.fetchDemoStatusApi).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("button", { name: /Development Demo Accounts/i })).not.toBeInTheDocument();
  });

  it.each(FIVE_DEMO_ACCOUNTS)(
    "populates credentials and authenticates through FastAPI login for $email ($role)",
    async ({ email, role }) => {
      vi.stubEnv("VITE_ENABLE_DEMO_ACCOUNTS", "true");
      vi.spyOn(api, "fetchDemoStatusApi").mockResolvedValue({ enabled: true });

      const rolePerms = DEMO_ROLES.find((r) => r.name === role)!.permissions;
      const loginSpy = vi.spyOn(api, "loginApi").mockResolvedValue({
        access_token: `acc-${role}`,
        refresh_token: `ref-${role}`,
        token_type: "bearer",
        expires_in_seconds: 1800,
        user: {
          id: `user-${role}`,
          email,
          full_name: `Seeded ${role}`,
          job_title: role,
          is_active: true,
          is_platform_admin: false,
          last_login_at: null,
          created_at: "2026-11-01T00:00:00Z",
        },
        memberships: [
          {
            organization_id: "org-acme",
            organization_name: "Acme Cloud Engineering",
            organization_slug: "acme-engineering",
            role_name: role,
            status: "active",
            permissions: rolePerms,
          },
        ],
      });
      const meSpy = vi.spyOn(api, "fetchCurrentUserApi").mockResolvedValue({
        user: {
          id: `user-${role}`,
          email,
          full_name: `Seeded ${role}`,
          job_title: role,
          is_active: true,
          is_platform_admin: false,
          last_login_at: null,
          created_at: "2026-11-01T00:00:00Z",
        },
        memberships: [
          {
            organization_id: "org-acme",
            organization_name: "Acme Cloud Engineering",
            organization_slug: "acme-engineering",
            role_name: role,
            status: "active",
            permissions: rolePerms,
          },
        ],
      });
      vi.spyOn(api, "fetchOrganizationsApi").mockResolvedValue([
        {
          id: "org-acme",
          name: "Acme Cloud Engineering",
          slug: "acme-engineering",
          industry: "Cloud SaaS",
          settings_json: {},
          is_active: true,
          role_name: role,
          permissions: rolePerms,
          created_at: "2026-11-01T00:00:00Z",
        },
      ]);
      vi.spyOn(api, "fetchAlertsApi").mockResolvedValue([]);
      vi.spyOn(api, "fetchDashboardSummaryApi").mockResolvedValue(DEMO_DASHBOARD);

      window.history.pushState({}, "", "/login");
      render(<App />);

      const toggleBtn = await screen.findByRole("button", { name: /Development Demo Accounts/i });
      expect(toggleBtn).toHaveAttribute("aria-expanded", "false");
      fireEvent.click(toggleBtn);
      expect(toggleBtn).toHaveAttribute("aria-expanded", "true");

      // Displays email and role, and Use Account populates form WITHOUT bypassing auth
      expect(screen.getByText(email)).toBeInTheDocument();
      const useBtn = screen.getByRole("button", { name: `Use Account ${email}` });
      fireEvent.click(useBtn);

      expect(loginSpy).not.toHaveBeenCalled();
      expect((screen.getByLabelText(/Work Email/i) as HTMLInputElement).value).toBe(email);
      expect((screen.getByLabelText(/Password/i) as HTMLInputElement).value).toBe("PulseDev!2026");
      expect(screen.queryByLabelText(/Preview Role/i)).not.toBeInTheDocument();

      // Must click the normal Sign In button to authenticate via FastAPI
      fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));

      await waitFor(() => {
        expect(loginSpy).toHaveBeenCalledWith({ email, password: "PulseDev!2026" });
        expect(meSpy).toHaveBeenCalledTimes(1);
      });
      expect(await screen.findByRole("heading", { name: /Portfolio Executive Dashboard/i })).toBeInTheDocument();
    }
  );
});
