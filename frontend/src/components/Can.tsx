import React from "react";
import { useAuth } from "../context/AuthContext";

interface CanProps {
  permission?: string;
  anyOf?: string[];
  fallback?: React.ReactNode;
  children: React.ReactNode;
}

export function Can({ permission, anyOf, fallback = null, children }: CanProps) {
  const { hasPermission, hasAnyPermission } = useAuth();

  const allowed =
    (permission ? hasPermission(permission) : true) &&
    (anyOf && anyOf.length > 0 ? hasAnyPermission(anyOf) : true);

  return allowed ? <>{children}</> : <>{fallback}</>;
}
