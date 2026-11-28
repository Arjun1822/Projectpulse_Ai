"""Authentication, token refresh/revocation, profile, and password-reset endpoints."""

from __future__ import annotations

from datetime import timedelta
import re
import uuid

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_user
from app.core.config import settings
from app.core.rbac import ROLE_DEFINITIONS, RoleName
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_jwt_token,
    ensure_utc,
    generate_opaque_token,
    hash_password,
    hash_token,
    utc_now,
    verify_password,
)
from app.database.session import get_db
from app.models.rbac import (
    Organization,
    OrganizationMember,
    PasswordResetToken,
    RefreshToken,
    Role,
    User,
)
from app.models.risk import NotificationPreference
from app.schemas.auth import (
    AuthTokenResponse,
    CurrentUserResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    MembershipSummary,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserResponse,
)
from app.services.rbac_service import get_role_permission_codes, record_audit_log, seed_rbac_defaults

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.get("/demo-status")
def get_demo_status() -> dict[str, bool]:
    """Report whether development demo-account helper UI is enabled (never returns credentials)."""
    is_enabled = (
        settings.APP_ENV.lower().strip() == "development"
        and settings.ENABLE_DEV_DEMO_ACCOUNTS
    )
    return {"enabled": is_enabled}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:80] or "organization"


def _build_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        job_title=user.job_title,
        is_active=user.is_active,
        is_platform_admin=user.is_platform_admin,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def _build_memberships_summary(db: Session, user: User) -> list[MembershipSummary]:
    if user.is_platform_admin:
        orgs = db.scalars(select(Organization).where(Organization.is_active.is_(True))).all()
        platform_perms = sorted(ROLE_DEFINITIONS[RoleName.PLATFORM_ADMIN]["permissions"])  # type: ignore[arg-type]
        return [
            MembershipSummary(
                organization_id=org.id,
                organization_name=org.name,
                organization_slug=org.slug,
                role_name=RoleName.PLATFORM_ADMIN.value,
                status="active",
                permissions=platform_perms,
            )
            for org in orgs
        ]

    rows = db.scalars(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.organization), joinedload(OrganizationMember.role))
        .where(OrganizationMember.user_id == user.id)
    ).all()
    summaries: list[MembershipSummary] = []
    for row in rows:
        if not row.organization.is_active or row.status != "active":
            continue
        perms = sorted(get_role_permission_codes(db, row.role_id))
        summaries.append(
            MembershipSummary(
                organization_id=row.organization_id,
                organization_name=row.organization.name,
                organization_slug=row.organization.slug,
                role_name=row.role.name,
                status=row.status,
                permissions=perms,
            )
        )
    return summaries


def _issue_session_tokens(db: Session, user: User) -> tuple[str, str]:
    access_token = create_access_token(
        subject_user_id=user.id,
        email=user.email,
        is_platform_admin=user.is_platform_admin,
    )
    raw_refresh, jti, expires_at = create_refresh_token(subject_user_id=user.id)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_jti=jti,
            token_hash=hash_token(raw_refresh),
            expires_at=expires_at,
        )
    )
    return access_token, raw_refresh


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Register a new user and create their initial organization with ORGANIZATION_OWNER role."""
    roles = seed_rbac_defaults(db)
    email_norm = payload.email.strip().lower()

    existing = db.scalar(select(User).where(User.email == email_norm))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    base_slug = _slugify(payload.organization_name)
    slug = base_slug
    if db.scalar(select(Organization).where(Organization.slug == slug)) is not None:
        slug = f"{base_slug[:70]}-{uuid.uuid4().hex[:6]}"

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        job_title=payload.job_title.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_platform_admin=False,
        last_login_at=utc_now(),
    )
    org = Organization(
        name=payload.organization_name.strip(),
        slug=slug,
        industry="Software Engineering",
        settings_json={"delay_tolerance_days": settings.DEFAULT_DELAY_TOLERANCE_DAYS},
    )
    db.add_all([user, org])
    db.flush()

    owner_role: Role = roles[RoleName.ORGANIZATION_OWNER.value]
    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role_id=owner_role.id,
            status="active",
            invited_by_user_id=user.id,
        )
    )
    db.add(
        NotificationPreference(
            organization_id=org.id,
            user_id=user.id,
            in_app_enabled=True,
            email_enabled=True,
            min_severity="MEDIUM",
            digest_frequency="IMMEDIATE",
        )
    )

    access_token, raw_refresh = _issue_session_tokens(db, user)
    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=user.id,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "organization_id": org.id},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_build_user_response(user),
        memberships=_build_memberships_summary(db, user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Authenticate credentials and issue access and refresh tokens."""
    seed_rbac_defaults(db)
    email_norm = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )

    user.last_login_at = utc_now()
    access_token, raw_refresh = _issue_session_tokens(db, user)
    memberships = _build_memberships_summary(db, user)
    primary_org_id = memberships[0].organization_id if memberships else None
    record_audit_log(
        db,
        organization_id=primary_org_id,
        actor_user_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_build_user_response(user),
        memberships=memberships,
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Validate and rotate a refresh token, rejecting revoked or expired tokens."""
    try:
        decoded = decode_jwt_token(payload.refresh_token, expected_type="refresh")
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        ) from exc

    jti = str(decoded.get("jti", ""))
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_jti == jti))
    if stored is None or stored.token_hash != hash_token(payload.refresh_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is unrecognized.",
        )
    if stored.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked.",
        )
    expires_utc = ensure_utc(stored.expires_at)
    if expires_utc is None or expires_utc <= utc_now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive or unavailable.",
        )

    stored.revoked_at = utc_now()
    access_token, new_refresh = _issue_session_tokens(db, user)
    db.commit()

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_build_user_response(user),
        memberships=_build_memberships_summary(db, user),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Revoke provided refresh token (or all active user refresh tokens) on logout."""
    now = utc_now()
    if payload.refresh_token:
        token_digest = hash_token(payload.refresh_token)
        stored = db.scalar(
            select(RefreshToken).where(
                RefreshToken.user_id == current_user.id,
                RefreshToken.token_hash == token_digest,
                RefreshToken.revoked_at.is_(None),
            )
        )
        if stored is not None:
            stored.revoked_at = now
    else:
        active_tokens = db.scalars(
            select(RefreshToken).where(
                RefreshToken.user_id == current_user.id,
                RefreshToken.revoked_at.is_(None),
            )
        ).all()
        for tok in active_tokens:
            tok.revoked_at = now

    memberships = _build_memberships_summary(db, current_user)
    record_audit_log(
        db,
        organization_id=memberships[0].organization_id if memberships else None,
        actor_user_id=current_user.id,
        action="auth.logout",
        resource_type="user",
        resource_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=CurrentUserResponse)
def read_current_user(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CurrentUserResponse:
    """Return authenticated user profile and active organization memberships."""
    return CurrentUserResponse(
        user=_build_user_response(current_user),
        memberships=_build_memberships_summary(db, current_user),
    )


@router.patch("/me", response_model=UserResponse)
def update_current_user_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update authenticated user's own profile details."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.job_title is not None:
        current_user.job_title = payload.job_title.strip()
    db.commit()
    db.refresh(current_user)
    return _build_user_response(current_user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> ForgotPasswordResponse:
    """Create a single-use expiring password reset token without leaking email existence."""
    email_norm = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    preview: str | None = None
    if user is not None and user.is_active:
        raw_token = generate_opaque_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=utc_now() + timedelta(minutes=30),
            )
        )
        db.commit()
        if settings.APP_DEBUG:
            preview = raw_token
    return ForgotPasswordResponse(
        message="If the email is registered and active, a password reset link has been generated.",
        reset_token_preview=preview,
    )


@router.post("/reset-password", status_code=status.HTTP_200_OK)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Verify reset token, update password hash, and revoke existing refresh sessions."""
    tok_hash = hash_token(payload.token)
    reset_row = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == tok_hash)
    )
    if reset_row is None or reset_row.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used reset token.")
    expires_utc = ensure_utc(reset_row.expires_at)
    if expires_utc is None or expires_utc <= utc_now():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password reset token has expired.")

    user = db.get(User, reset_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is unavailable.")

    now = utc_now()
    user.password_hash = hash_password(payload.new_password)
    reset_row.used_at = now

    for rt in db.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
    ).all():
        rt.revoked_at = now

    record_audit_log(
        db,
        organization_id=None,
        actor_user_id=user.id,
        action="auth.password_reset",
        resource_type="user",
        resource_id=user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password reset successfully. Please sign in with your new password."}
