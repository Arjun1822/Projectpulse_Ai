import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import App from "./App";
import { SystemHealthPage } from "./pages/SystemHealthPage";
import * as api from "./services/api";

describe("App Entry & Phase 1 System Health Integration", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders ProjectPulse AI heading and live API/DB health status", async () => {
    vi.spyOn(api, "fetchApiHealth").mockResolvedValue({
      status: "ok",
      service: "ProjectPulse AI",
      version: "0.1.0",
      environment: "development",
      timestamp: "2026-11-28T05:00:00Z",
    });
    vi.spyOn(api, "fetchDatabaseHealth").mockResolvedValue({
      status: "ok",
      timestamp: "2026-11-28T05:00:00Z",
      connected: true,
      dialect: "mysql",
      server_version: "8.0.43",
      database: "projectpulse_ai",
      error: null,
    });

    render(<SystemHealthPage />);
    expect(screen.getByRole("heading", { name: /ProjectPulse AI/i })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/OK \(v0\.1\.0 · development\)/i)).toBeInTheDocument();
      expect(screen.getByText(/CONNECTED \(mysql 8\.0\.43\)/i)).toBeInTheDocument();
    });
  });

  it("displays accessible error alert when backend API is unreachable", async () => {
    vi.spyOn(api, "fetchApiHealth").mockRejectedValue(new Error("Network Error"));
    vi.spyOn(api, "fetchDatabaseHealth").mockRejectedValue(new Error("Network Error"));

    render(<SystemHealthPage />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/Backend Connection Unavailable/i);
      expect(screen.getByRole("alert")).toHaveTextContent(/Network Error/i);
    });
  });

  it("redirects unauthenticated root navigation cleanly to login screen", async () => {
    vi.spyOn(api, "fetchDemoStatusApi").mockResolvedValue({ enabled: false });
    window.sessionStorage.clear();
    window.history.pushState({}, "", "/");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Sign in to workspace/i })).toBeInTheDocument();
    });
  });
});
