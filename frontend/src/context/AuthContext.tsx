import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  configureApiAuthBridge,
  fetchCurrentUserApi,
  fetchOrganizationsApi,
  loginApi,
  logoutApi,
  registerApi,
} from "../services/api";
import type { MembershipSummary, Organization, RoleName, User } from "../types";

interface AuthContextValue {
  isLoading: boolean;
  isAuthenticated: boolean;
  sessionNotice: string | null;
  clearSessionNotice: () => void;
  user: User | null;
  memberships: MembershipSummary[];
  organizations: Organization[];
  activeOrganizationId: string | null;
  activeOrganization: Organization | null;
  currentRole: RoleName | null;
  permissions: Set<string>;
  hasPermission: (permission: string) => boolean;
  hasAnyPermission: (permissions: string[]) => boolean;
  switchOrganization: (orgId: string) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    job_title: string;
    organization_name: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshAuthState: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const SESSION_ACCESS_KEY = "pp_session_access_token";
const SESSION_REFRESH_KEY = "pp_session_refresh_token";
const SESSION_ORG_KEY = "pp_session_active_org_id";

function readSessionValue(key: string): string | null {
  try {
    return window.sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeSessionValue(key: string, value: string | null): void {
  try {
    if (value === null) {
      window.sessionStorage.removeItem(key);
    } else {
      window.sessionStorage.setItem(key, value);
    }
  } catch {
    // Ignore storage unavailability
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(() => readSessionValue(SESSION_ACCESS_KEY));
  const [refreshToken, setRefreshToken] = useState<string | null>(() => readSessionValue(SESSION_REFRESH_KEY));
  const [activeOrganizationId, setActiveOrganizationId] = useState<string | null>(() =>
    readSessionValue(SESSION_ORG_KEY)
  );
  const [user, setUser] = useState<User | null>(null);
  const [memberships, setMemberships] = useState<MembershipSummary[]>([]);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const accessTokenRef = useRef<string | null>(accessToken);
  const refreshTokenRef = useRef<string | null>(refreshToken);
  accessTokenRef.current = accessToken;
  refreshTokenRef.current = refreshToken;

  const persistTokens = useCallback((nextAccess: string | null, nextRefresh: string | null) => {
    accessTokenRef.current = nextAccess;
    refreshTokenRef.current = nextRefresh;
    setAccessToken(nextAccess);
    setRefreshToken(nextRefresh);
    writeSessionValue(SESSION_ACCESS_KEY, nextAccess);
    writeSessionValue(SESSION_REFRESH_KEY, nextRefresh);
  }, []);

  const handleSessionExpired = useCallback(() => {
    persistTokens(null, null);
    setUser(null);
    setMemberships([]);
    setOrganizations([]);
    setActiveOrganizationId(null);
    writeSessionValue(SESSION_ORG_KEY, null);
    setSessionNotice("Your session expired or was revoked. Please sign in again.");
  }, [persistTokens]);

  useEffect(() => {
    configureApiAuthBridge({
      getAccessToken: () => accessTokenRef.current,
      getRefreshToken: () => refreshTokenRef.current,
      onTokensRefreshed: (newAccess, newRefresh) => {
        persistTokens(newAccess, newRefresh);
      },
      onSessionExpired: handleSessionExpired,
    });
    return () => configureApiAuthBridge(null);
  }, [persistTokens, handleSessionExpired]);

  const selectInitialOrg = useCallback(
    (orgs: Organization[], preferredOrgId?: string | null) => {
      if (orgs.length === 0) {
        setActiveOrganizationId(null);
        writeSessionValue(SESSION_ORG_KEY, null);
        return;
      }
      const saved = preferredOrgId || readSessionValue(SESSION_ORG_KEY);
      const match = orgs.find((o) => o.id === saved) || orgs[0];
      setActiveOrganizationId(match.id);
      writeSessionValue(SESSION_ORG_KEY, match.id);
    },
    []
  );

  const hydrateAuthoritativeIdentity = useCallback(
    async (preferredOrgId?: string | null) => {
      const [meRes, orgsRes] = await Promise.all([fetchCurrentUserApi(), fetchOrganizationsApi()]);
      setUser(meRes.user);
      setMemberships(meRes.memberships);
      setOrganizations(orgsRes);
      selectInitialOrg(orgsRes, preferredOrgId ?? meRes.memberships[0]?.organization_id ?? null);
    },
    [selectInitialOrg]
  );

  const refreshAuthState = useCallback(async () => {
    const tok = accessTokenRef.current;
    if (!tok) {
      setUser(null);
      setMemberships([]);
      setOrganizations([]);
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    try {
      await hydrateAuthoritativeIdentity();
    } catch {
      persistTokens(null, null);
      setUser(null);
      setMemberships([]);
      setOrganizations([]);
    } finally {
      setIsLoading(false);
    }
  }, [hydrateAuthoritativeIdentity, persistTokens]);

  useEffect(() => {
    void refreshAuthState();
  }, []); // Hydrate session & authoritative backend permissions on mount

  const login = useCallback(
    async (email: string, password: string) => {
      setSessionNotice(null);
      const auth = await loginApi({ email, password });
      persistTokens(auth.access_token, auth.refresh_token);
      await hydrateAuthoritativeIdentity(auth.memberships[0]?.organization_id || null);
    },
    [hydrateAuthoritativeIdentity, persistTokens]
  );

  const register = useCallback(
    async (payload: {
      email: string;
      password: string;
      full_name: string;
      job_title: string;
      organization_name: string;
    }) => {
      setSessionNotice(null);
      const auth = await registerApi(payload);
      persistTokens(auth.access_token, auth.refresh_token);
      await hydrateAuthoritativeIdentity(auth.memberships[0]?.organization_id || null);
    },
    [hydrateAuthoritativeIdentity, persistTokens]
  );

  const logout = useCallback(async () => {
    const rt = refreshTokenRef.current;
    try {
      if (accessTokenRef.current) {
        await logoutApi(rt);
      }
    } catch {
      // Clear session state cleanly even if network fails
    } finally {
      persistTokens(null, null);
      setUser(null);
      setMemberships([]);
      setOrganizations([]);
      setActiveOrganizationId(null);
      writeSessionValue(SESSION_ORG_KEY, null);
      setSessionNotice(null);
    }
  }, [persistTokens]);

  const switchOrganization = useCallback((orgId: string) => {
    setActiveOrganizationId(orgId);
    writeSessionValue(SESSION_ORG_KEY, orgId);
  }, []);

  const activeOrganization = useMemo(() => {
    if (!activeOrganizationId) return organizations[0] || null;
    return organizations.find((o) => o.id === activeOrganizationId) || organizations[0] || null;
  }, [organizations, activeOrganizationId]);

  const currentRole = useMemo<RoleName | null>(() => {
    if (!activeOrganization) return user?.is_platform_admin ? "PLATFORM_ADMIN" : null;
    const match = memberships.find((m) => m.organization_id === activeOrganization.id);
    return (activeOrganization.role_name || match?.role_name || null) as RoleName | null;
  }, [activeOrganization, memberships, user]);

  const permissions = useMemo(() => {
    if (!activeOrganization) return new Set<string>();
    const match = memberships.find((m) => m.organization_id === activeOrganization.id);
    const list = activeOrganization.permissions?.length
      ? activeOrganization.permissions
      : match?.permissions || [];
    return new Set<string>(list);
  }, [activeOrganization, memberships]);

  const hasPermission = useCallback((permission: string) => permissions.has(permission), [permissions]);
  const hasAnyPermission = useCallback(
    (perms: string[]) => perms.some((p) => permissions.has(p)),
    [permissions]
  );

  const value: AuthContextValue = {
    isLoading,
    isAuthenticated: Boolean(user && accessToken),
    sessionNotice,
    clearSessionNotice: () => setSessionNotice(null),
    user,
    memberships,
    organizations,
    activeOrganizationId: activeOrganization?.id || activeOrganizationId,
    activeOrganization,
    currentRole,
    permissions,
    hasPermission,
    hasAnyPermission,
    switchOrganization,
    login,
    register,
    logout,
    refreshAuthState,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
