import React from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { LoadingState } from "./AsyncStates";

interface ProtectedRouteProps {
  requiredPermission?: string;
  requiredAnyPermissions?: string[];
  children?: React.ReactNode;
}

export function ProtectedRoute({
  requiredPermission,
  requiredAnyPermissions,
  children,
}: ProtectedRouteProps) {
  const { isLoading, isAuthenticated, hasPermission, hasAnyPermission } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950">
        <LoadingState message="Verifying session and organization permissions..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requiredPermission && !hasPermission(requiredPermission)) {
    return (
      <Navigate
        to="/unauthorized"
        state={{ missingPermission: requiredPermission, from: location.pathname }}
        replace
      />
    );
  }

  if (requiredAnyPermissions && requiredAnyPermissions.length > 0 && !hasAnyPermission(requiredAnyPermissions)) {
    return (
      <Navigate
        to="/unauthorized"
        state={{ missingPermission: requiredAnyPermissions.join(" or "), from: location.pathname }}
        replace
      />
    );
  }

  return children ? <>{children}</> : <Outlet />;
}
