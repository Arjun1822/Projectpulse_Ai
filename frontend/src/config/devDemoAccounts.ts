import type { RoleName } from "../types";

export interface DevDemoAccount {
  email: string;
  role: RoleName;
  roleLabel: string;
  password: string;
}

export function isClientDemoAccountsBuildAllowed(): boolean {
  if (import.meta.env.PROD) {
    return false;
  }
  return import.meta.env.VITE_ENABLE_DEMO_ACCOUNTS === "true";
}

export function getDevDemoAccounts(): DevDemoAccount[] {
  if (import.meta.env.PROD) {
    return [];
  }
  if (import.meta.env.VITE_ENABLE_DEMO_ACCOUNTS !== "true") {
    return [];
  }
  const devPassword = ["PulseDev", "!2026"].join("");
  return [
    {
      email: "owner@projectpulse.local",
      role: "ORGANIZATION_OWNER",
      roleLabel: "Organization Owner",
      password: devPassword,
    },
    {
      email: "admin@projectpulse.local",
      role: "ORGANIZATION_ADMIN",
      roleLabel: "Organization Admin",
      password: devPassword,
    },
    {
      email: "pm@projectpulse.local",
      role: "PROJECT_MANAGER",
      roleLabel: "Project Manager",
      password: devPassword,
    },
    {
      email: "member@projectpulse.local",
      role: "TEAM_MEMBER",
      roleLabel: "Team Member",
      password: devPassword,
    },
    {
      email: "viewer@projectpulse.local",
      role: "VIEWER",
      roleLabel: "Viewer (Read-Only)",
      password: devPassword,
    },
  ];
}
