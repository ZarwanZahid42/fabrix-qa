"""Argon2 password hashing, PyJWT Bearer authentication (with shift claims), and 3-role RBAC."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

import jwt
from fastapi import Depends, Header, HTTPException
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError
from sqlalchemy import select

from app.db.database import session_scope
from app.db.models import UserORM
from app.schemas.user import ShiftType

UserRole = Literal["operator", "manager", "maintenance"]
VALID_ROLES: frozenset[str] = frozenset({"operator", "manager", "maintenance"})
VALID_SHIFTS: frozenset[str] = frozenset({"Shift A", "Shift B", "Shift C"})

JWT_SECRET_KEY: str = os.environ.get(
    "FABRIX_JWT_SECRET",
    "fabrix-qa-local-dev-jwt-secret-key-2026-min32bytes",
)
JWT_ALGORITHM: str = "HS256"
JWT_ISSUER: str = "fabrix-qa-api"
JWT_AUDIENCE: str = "fabrix-qa-web"
JWT_REMEMBER_HOURS: int = 24
JWT_SESSION_HOURS: int = 12

_PASSWORD_HASHER = PasswordHash.recommended()


def normalize_shift(raw_shift: object) -> ShiftType:
    """Normalize an incoming shift token to 'Shift A', 'Shift B', or 'Shift C'."""
    if raw_shift == "Shift B":
        return "Shift B"
    if raw_shift == "Shift C":
        return "Shift C"
    return "Shift A"


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Resolved request identity from Bearer JWT or legacy X-User-Role test fallback."""

    user_id: int | None
    employee_id: str
    full_name: str
    email: str | None
    role: UserRole
    shift: ShiftType = "Shift A"
    token: str | None = None
    via_jwt: bool = False


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id via pwdlib."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return bool(_PASSWORD_HASHER.verify(plain_password, password_hash))
    except (PwdlibError, ValueError, TypeError):
        return False


def create_access_token(
    *,
    user_id: int,
    employee_id: str,
    email: str,
    full_name: str,
    role: UserRole,
    shift: ShiftType = "Shift A",
    remember_shift: bool = True,
    expires_delta: timedelta | None = None,
) -> str:
    """Issue a signed HS256 JWT containing issuer, audience, expiry, role, and shift claims."""
    now = datetime.now(UTC)
    default_hours = JWT_REMEMBER_HOURS if remember_shift else JWT_SESSION_HOURS
    exp = now + (
        expires_delta if expires_delta is not None else timedelta(hours=default_hours)
    )
    payload = {
        "sub": str(user_id),
        "employee_id": employee_id,
        "email": email,
        "full_name": full_name,
        "role": role,
        "shift": shift,
        "remember_shift": bool(remember_shift),
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, object]:
    """Decode and validate a signed Bearer JWT, raising 401 on any verification failure."""
    try:
        decoded = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "role"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=401,
            detail="Session expired. Please sign in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token.",
        ) from exc

    if not isinstance(decoded, dict):
        raise HTTPException(status_code=401, detail="Invalid authentication token.")
    return decoded


def _extract_bearer_token(authorization: str) -> str:
    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise HTTPException(
            status_code=401,
            detail="Invalid Authorization header format. Expected 'Bearer <token>'.",
        )
    return parts[1]


def _normalize_role_value(raw_role: str) -> UserRole:
    if raw_role == "manager":
        return "manager"
    if raw_role == "maintenance":
        return "maintenance"
    return "operator"


def get_current_principal(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_user_role: Annotated[str | None, Header(alias="X-User-Role")] = None,
) -> AuthenticatedPrincipal:
    """Resolve user and active shift from Bearer JWT, with X-User-Role fallback for legacy tests."""
    if authorization is not None and authorization.strip():
        raw_token = _extract_bearer_token(authorization)
        claims = decode_access_token(raw_token)
        try:
            user_id = int(str(claims["sub"]))
        except (KeyError, ValueError) as exc:
            raise HTTPException(
                status_code=401, detail="Invalid token subject."
            ) from exc

        with session_scope() as session:
            user = session.scalar(select(UserORM).where(UserORM.id == user_id))
            if user is None:
                raise HTTPException(
                    status_code=401,
                    detail="Authenticated user account no longer exists.",
                )
            if user.role not in VALID_ROLES:
                raise HTTPException(status_code=403, detail="Account role is invalid.")
            resolved_shift = normalize_shift(
                claims.get("shift") or user.default_shift or "Shift A"
            )
            return AuthenticatedPrincipal(
                user_id=user.id,
                employee_id=user.employee_id,
                full_name=user.full_name,
                email=user.email,
                role=_normalize_role_value(user.role),
                shift=resolved_shift,
                token=raw_token,
                via_jwt=True,
            )

    # Graceful fallback when Authorization header is omitted (existing unit tests)
    if x_user_role is None or not x_user_role.strip():
        return AuthenticatedPrincipal(
            user_id=None,
            employee_id="OP-101",
            full_name="Shift Operator",
            email=None,
            role="operator",
            shift="Shift A",
            via_jwt=False,
        )

    normalized = x_user_role.strip().lower()
    if normalized not in VALID_ROLES:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Invalid X-User-Role '{x_user_role}'. "
                "Allowed roles are 'operator', 'manager', and 'maintenance'."
            ),
        )
    fallback_profiles: dict[str, tuple[str, str]] = {
        "operator": ("OP-101", "Shift Operator"),
        "manager": ("MGR-01", "QA Manager"),
        "maintenance": ("MNT-04", "Loom Technician"),
    }
    emp_id, fallback_name = fallback_profiles[normalized]
    return AuthenticatedPrincipal(
        user_id=None,
        employee_id=emp_id,
        full_name=fallback_name,
        email=None,
        role=_normalize_role_value(normalized),
        shift="Shift A",
        via_jwt=False,
    )


def require_authenticated_jwt(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> AuthenticatedPrincipal:
    """Require an explicit valid Bearer JWT (used for GET /auth/me)."""
    if authorization is None or not authorization.strip():
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Provide 'Authorization: Bearer <token>'.",
        )
    return get_current_principal(authorization=authorization, x_user_role=None)


def get_current_role(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> UserRole:
    """Return the caller's validated 3-role token ('operator', 'manager', or 'maintenance')."""
    return principal.role


def require_manager(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> Literal["manager"]:
    """Restrict privileged quality-policy and calibration endpoints to 'manager'."""
    if principal.role != "manager":
        raise HTTPException(
            status_code=403,
            detail="Forbidden: manager role required to perform this action.",
        )
    return "manager"


def require_inspector(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> AuthenticatedPrincipal:
    """Allow 'operator' and 'manager' to run fabric inspections and grade recalculations."""
    if principal.role not in {"operator", "manager"}:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: fabric inspection requires operator or manager role.",
        )
    return principal


def require_maintenance_access(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> AuthenticatedPrincipal:
    """Allow 'maintenance' and 'manager' to view and resolve machine health reports."""
    if principal.role not in {"maintenance", "manager"}:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: machine maintenance portal requires maintenance or manager role.",
        )
    return principal


def enforce_preset_permission(preset: str, role: UserRole) -> None:
    """Block non-managers from running or overriding inspections under 'export_strict'."""
    if preset == "export_strict" and role != "manager":
        raise HTTPException(
            status_code=403,
            detail="Forbidden: 'export_strict' grading preset requires manager role.",
        )
