"""Role-Based Access Control (RBAC) policies and enforcement helpers."""

from __future__ import annotations

from enum import Enum
from fastapi import HTTPException


class Role(str, Enum):
    REPORTER = "reporter"
    STAKEHOLDER = "stakeholder"
    ENGINEER = "engineer"
    ADMIN = "admin"


ROLE_PERMISSIONS: dict[Role, set[str]] = {
    Role.REPORTER: {
        "chat:create",
        "chat:read",
        "ticket:read",
        "ticket:validate",
        "prd:read",
        "kb:read",
    },
    Role.STAKEHOLDER: {
        "chat:create",
        "chat:read",
        "ticket:read",
        "ticket:validate",
        "prd:read",
        "prd:approve",
        "prd:resolve_conflict",
        "followup:resolve",
        "kb:read",
        "kb:feedback",
    },
    Role.ENGINEER: {
        "chat:create",
        "chat:read",
        "ticket:read",
        "ticket:update",
        "ticket:validate",
        "prd:read",
        "pr:read",
        "pr:approve",
        "pr:reject",
        "sandbox:inspect",
        "followup:resolve",
        "kb:read",
        "kb:feedback",
        "eval:run",
    },
    Role.ADMIN: {
        "chat:create",
        "chat:read",
        "ticket:read",
        "ticket:update",
        "ticket:validate",
        "prd:read",
        "prd:approve",
        "prd:resolve_conflict",
        "pr:read",
        "pr:approve",
        "pr:reject",
        "sandbox:inspect",
        "compliance:override",
        "followup:resolve",
        "kb:read",
        "kb:write",
        "kb:feedback",
        "eval:run",
        "audit:read",
    },
}


def parse_role(role_str: str) -> Role:
    try:
        return Role(role_str.lower())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid role: {role_str}") from exc


def has_permission(role_str: str, permission: str) -> bool:
    role = parse_role(role_str)
    return permission in ROLE_PERMISSIONS[role]


def require_permission(role_str: str, permission: str) -> Role:
    role = parse_role(role_str)
    if permission not in ROLE_PERMISSIONS[role]:
        raise HTTPException(
            status_code=403,
            detail=f"Role '{role.value}' lacks permission '{permission}'.",
        )
    return role
