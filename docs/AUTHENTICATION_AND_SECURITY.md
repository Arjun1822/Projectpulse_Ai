# ProjectPulse AI — Authentication & Security Architecture

## 1. Password Hashing & Token Cryptography

**Source:** [backend/app/core/security.py](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/backend/app/core/security.py)

- **Password Storage:** Uses `bcrypt` (`bcrypt.gensalt(rounds=12)`) via `hash_password()` and constant-time comparison via `verify_password()`. Plaintext passwords are never stored or returned.
- **JWT Access Tokens:** Signed with HS256 using `settings.SECRET_KEY`, short-lived (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 30 min), containing `sub` (`user.id`), `email`, `is_platform_admin`, `type="access"`, `jti`, `iat`, and `exp`.
- **JWT Refresh Tokens & Rotation:** Long-lived tokens (`REFRESH_TOKEN_EXPIRE_DAYS`, default 7 days) with `type="refresh"` and unique `jti`. Stored in `refresh_tokens` as deterministic SHA-256 digests (`hash_token()`) alongside `revoked_at` and `expires_at`.
  - Calling `POST /api/v1/auth/refresh` verifies signature, `type="refresh"`, database `token_hash` match, `revoked_at IS NULL`, and expiration; marks the previous token revoked; and issues a new rotated pair. Reusing any previously rotated or logged-out refresh token fails with `HTTP 401`.
- **Password Reset Tokens:** `POST /api/v1/auth/forgot-password` generates an opaque 32-byte URL-safe token stored as SHA-256 hash in `password_reset_tokens` with 30-minute TTL without disclosing email existence. `POST /api/v1/auth/reset-password` consumes the single-use token (`used_at`), updates the bcrypt password hash, and revokes all active refresh tokens for that account.

## 2. Production Secret Validation & Headers

**Source:** [backend/app/core/config.py](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/backend/app/core/config.py), [backend/app/main.py](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/backend/app/main.py)

- Startup validator refuses placeholder or `<32`-char `SECRET_KEY` when `APP_ENV` is `production` or `staging`.
- Response hardening middleware injects `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.
- Unhandled exception handler logs stack traces server-side and returns sanitized JSON `{detail: "Internal server error", request_id}` without leaking internal DB strings or secrets.

## 3. Immutable Audit Logging

**Table:** `audit_logs` ([backend/app/models/rbac.py](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/backend/app/models/rbac.py))

All critical security and operational events append an entry containing `organization_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `details_json`, and `ip_address`:
- Authentication & password reset (`auth.login`, `auth.logout`, `auth.register`, `auth.password_reset`)
- Organization & RBAC changes (`organization.created`, `organization.updated`, `member.added`, `member.updated`, `member.removed`)
- Project & execution changes (`project.created`, `project.updated`, `project.deleted`, `project.member_assigned`, `project.member_removed`, `task.created`, `task.updated`, `task.deleted`)
- Risk scoring, alerts, integrations, and exports (`risk.prediction_run`, `alert.updated`, `recommendation.updated`, `report.exported`, `integration.jira_configured`, `integration.jira_sync_requested`)

## 4. Frontend Session Handling

**Source:** [frontend/src/context/AuthContext.tsx](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/context/AuthContext.tsx), [frontend/src/services/api.ts](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/frontend/src/services/api.ts)

- Trusted user roles and permission arrays are **never** read from or trusted in `localStorage`. Upon load or login, React hydrates identity, active organizations, role, and permission codes directly from `/api/v1/auth/me` and `/api/v1/organizations`.
- Axios response interceptor catches `401 Unauthorized`, acquires a single-flight lock to call `/api/v1/auth/refresh`, retries the failed request with the refreshed bearer token, or clears state and displays an expiration banner on `/login` if refresh fails.
- Client-side role switching and authentication bypass are disabled; every login submits credentials to `POST /api/v1/auth/login` and immediately hydrates authoritative roles/permissions via `/api/v1/auth/me` and `/api/v1/organizations`.
- Development-only convenience credentials on `/login` ("Development Demo Accounts") are displayed **only** when `!import.meta.env.PROD`, `VITE_ENABLE_DEMO_ACCOUNTS === "true"`, and backend `GET /api/v1/auth/demo-status` returns `{"enabled": true}` (`APP_ENV=development` and `ENABLE_DEV_DEMO_ACCOUNTS=true`). In production builds (`vite build`), demo credentials are stripped from the JavaScript bundle (`0` occurrences verified in `frontend/dist/`), and `Settings` rejects `ENABLE_DEV_DEMO_ACCOUNTS=true` in `production`/`staging`.
