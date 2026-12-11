"""Pydantic v2 user, signup, login (email or employee_id + shift), and Bearer JWT contracts."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

UserRoleType = Literal["operator", "manager", "maintenance"]
ShiftType = Literal["Shift A", "Shift B", "Shift C"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_EMP_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")


class UserPublic(BaseModel):
    """Safe public representation of an authenticated FabriX-QA factory user."""

    id: int
    employee_id: str
    full_name: str
    email: str
    role: UserRoleType
    shift: ShiftType = "Shift A"
    created_at: str


class SignupRequest(BaseModel):
    """Payload for POST /auth/signup."""

    model_config = ConfigDict(extra="forbid")
    full_name: str = Field(min_length=2, max_length=120)
    employee_id: str = Field(min_length=2, max_length=32)
    email: str = Field(min_length=5, max_length=180)
    password: str = Field(min_length=8, max_length=128)
    role: UserRoleType = "operator"
    shift: ShiftType = "Shift A"

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("employee_id")
    @classmethod
    def clean_employee_id(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not _EMP_ID_RE.fullmatch(normalized):
            raise ValueError(
                "Employee ID must be 2–32 letters, digits, hyphens, or underscores (e.g. OP-105)."
            )
        return normalized

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not _EMAIL_RE.fullmatch(normalized):
            raise ValueError("Enter a valid work email address.")
        return normalized


class LoginRequest(BaseModel):
    """Payload for POST /auth/login supporting identifier (email or employee_id) and active shift."""

    model_config = ConfigDict(extra="forbid")
    identifier: str | None = Field(default=None, max_length=180)
    email: str | None = Field(default=None, max_length=180)
    password: str = Field(min_length=1, max_length=128)
    shift: ShiftType = "Shift A"
    remember_shift: bool = True

    @model_validator(mode="after")
    def ensure_identifier_or_email(self) -> LoginRequest:
        raw = (
            self.identifier
            if self.identifier is not None and self.identifier.strip()
            else self.email
        )
        cleaned = (raw or "").strip()
        if not cleaned:
            raise ValueError("Enter your work email or employee ID.")
        self.identifier = cleaned
        return self


class AuthTokenResponse(BaseModel):
    """Standard JWT authentication response for /auth/signup, /auth/login, and /auth/me."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserPublic
