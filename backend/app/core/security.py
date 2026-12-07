"""Role-based access control helpers using the optional X-User-Role request header."""

from typing import Annotated, Literal

from fastapi import Depends, Header, HTTPException

UserRole = Literal["operator", "manager"]
VALID_ROLES: set[str] = {"operator", "manager"}


def get_current_role(
    x_user_role: Annotated[str | None, Header(alias="X-User-Role")] = None,
) -> UserRole:
    """Resolve caller role; defaults to 'operator' and rejects unknown roles."""
    if x_user_role is None or not x_user_role.strip():
        return "operator"
    normalized = x_user_role.strip().lower()
    if normalized not in VALID_ROLES:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Invalid X-User-Role '{x_user_role}'. "
                "Allowed roles are 'operator' and 'manager'."
            ),
        )
    return "manager" if normalized == "manager" else "operator"


def require_manager(
    role: Annotated[UserRole, Depends(get_current_role)],
) -> Literal["manager"]:
    """Restrict privileged quality-control operations to the 'manager' role."""
    if role != "manager":
        raise HTTPException(
            status_code=403,
            detail=(
                "Forbidden: manager role required. "
                "Include header 'X-User-Role: manager' to perform this action."
            ),
        )
    return "manager"
