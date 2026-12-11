"""JWT authentication endpoints: POST /auth/signup, POST /auth/login (email or employee_id + shift), and GET /auth/me."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.security import (
    AuthenticatedPrincipal,
    create_access_token,
    hash_password,
    normalize_shift,
    require_authenticated_jwt,
    verify_password,
)
from app.db.database import get_db_session
from app.db.models import UserORM
from app.schemas.user import (
    AuthTokenResponse,
    LoginRequest,
    ShiftType,
    SignupRequest,
    UserPublic,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_public(
    user: UserORM, *, active_shift: ShiftType | None = None
) -> UserPublic:
    shift_value = active_shift or normalize_shift(user.default_shift)
    return UserPublic(
        id=user.id,
        employee_id=user.employee_id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,  # type: ignore[arg-type]
        shift=shift_value,
        created_at=user.created_at,
    )


@router.post("/signup", response_model=AuthTokenResponse, status_code=201)
def signup(
    payload: SignupRequest,
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthTokenResponse:
    """Register a new operator, manager, or maintenance account with unique email and employee_id."""
    existing_email = session.scalar(
        select(UserORM).where(func.lower(UserORM.email) == payload.email.lower())
    )
    if existing_email is not None:
        raise HTTPException(
            status_code=409,
            detail="An account with this email address already exists.",
        )

    existing_emp = session.scalar(
        select(UserORM).where(
            func.lower(UserORM.employee_id) == payload.employee_id.lower()
        )
    )
    if existing_emp is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Employee ID '{payload.employee_id}' is already registered.",
        )

    created_at = datetime.now(UTC).isoformat()
    user = UserORM(
        employee_id=payload.employee_id,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        default_shift=payload.shift,
        created_at=created_at,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    token = create_access_token(
        user_id=user.id,
        employee_id=user.employee_id,
        email=user.email,
        full_name=user.full_name,
        role=payload.role,
        shift=payload.shift,
        remember_shift=True,
    )
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        user=_to_user_public(user, active_shift=payload.shift),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthTokenResponse:
    """Verify email or employee_id (case-insensitive) + password and embed active shift in JWT."""
    assert payload.identifier is not None
    needle = payload.identifier.strip().lower()
    user = session.scalar(
        select(UserORM).where(
            or_(
                func.lower(UserORM.email) == needle,
                func.lower(UserORM.employee_id) == needle,
            )
        )
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid email/employee ID or password.",
        )

    token = create_access_token(
        user_id=user.id,
        employee_id=user.employee_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        shift=payload.shift,
        remember_shift=payload.remember_shift,
    )
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        user=_to_user_public(user, active_shift=payload.shift),
    )


@router.get("/me", response_model=AuthTokenResponse)
def get_me(
    principal: Annotated[AuthenticatedPrincipal, Depends(require_authenticated_jwt)],
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthTokenResponse:
    """Validate Bearer JWT and return user profile with the active shift claim."""
    assert principal.user_id is not None
    user = session.scalar(select(UserORM).where(UserORM.id == principal.user_id))
    if user is None:
        raise HTTPException(status_code=401, detail="User account not found.")

    token = principal.token or create_access_token(
        user_id=user.id,
        employee_id=user.employee_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        shift=principal.shift,
    )
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        user=_to_user_public(user, active_shift=principal.shift),
    )
