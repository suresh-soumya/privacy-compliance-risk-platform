"""Seed reference data — roles, permissions, role-permission assignments

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-29 08:46:00

Inserts:
  - 6 system roles
  - All module × action permission combinations
  - Role-permission assignments matching the PRD RBAC matrix
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------

ROLES = [
    {"id": 1, "role_name": "super_admin",       "description": "Full platform administrator with unrestricted access.", "is_system": True},
    {"id": 2, "role_name": "dpo",               "description": "Data Protection Officer — approves assessments and oversees compliance.", "is_system": True},
    {"id": 3, "role_name": "compliance_analyst","description": "Conducts assessments, manages risks and controls.", "is_system": True},
    {"id": 4, "role_name": "it_engineer",       "description": "Manages technical controls and incident response.", "is_system": True},
    {"id": 5, "role_name": "auditor",           "description": "Read-only access for audit and review purposes.", "is_system": True},
    {"id": 6, "role_name": "data_owner",        "description": "Business-unit owner responsible for their processing activities.", "is_system": True},
]

# All modules
MODULES = [
    "dashboard", "assessment", "questionnaire", "risk", "compliance",
    "incident", "dsar", "ropa", "report", "recommendation", "admin",
    "user", "organization", "auth",
]

# Actions per module (only those that make sense per module)
MODULE_ACTIONS = {
    "dashboard":     ["read"],
    "assessment":    ["create", "read", "update", "delete", "approve", "reject", "export", "assign"],
    "questionnaire": ["read", "update"],
    "risk":          ["create", "read", "update", "delete", "export", "assign"],
    "compliance":    ["read", "update", "export"],
    "incident":      ["create", "read", "update", "delete", "export", "assign"],
    "dsar":          ["create", "read", "update", "delete", "export", "assign", "verify"],
    "ropa":          ["create", "read", "update", "delete", "export"],
    "report":        ["create", "read", "delete", "export"],
    "recommendation":["create", "read", "update", "delete"],
    "admin":         ["read", "create", "update", "delete"],
    "user":          ["create", "read", "update", "delete"],
    "organization":  ["read", "update"],
    "auth":          ["login", "logout"],
}

# RBAC matrix: role_name → list of (module, action) granted
# super_admin gets everything — handled separately
ROLE_PERMISSIONS = {
    "dpo": [
        ("dashboard", "read"),
        ("assessment", "create"), ("assessment", "read"), ("assessment", "update"),
        ("assessment", "approve"), ("assessment", "reject"), ("assessment", "export"),
        ("questionnaire", "read"), ("questionnaire", "update"),
        ("risk", "create"), ("risk", "read"), ("risk", "update"), ("risk", "export"),
        ("compliance", "read"), ("compliance", "update"), ("compliance", "export"),
        ("incident", "create"), ("incident", "read"), ("incident", "update"), ("incident", "export"),
        ("dsar", "create"), ("dsar", "read"), ("dsar", "update"), ("dsar", "export"), ("dsar", "verify"),
        ("ropa", "create"), ("ropa", "read"), ("ropa", "update"), ("ropa", "export"),
        ("report", "create"), ("report", "read"), ("report", "export"),
        ("recommendation", "create"), ("recommendation", "read"), ("recommendation", "update"),
        ("user", "read"),
        ("organization", "read"), ("organization", "update"),
        ("auth", "login"), ("auth", "logout"),
    ],
    "compliance_analyst": [
        ("dashboard", "read"),
        ("assessment", "create"), ("assessment", "read"), ("assessment", "update"), ("assessment", "export"),
        ("questionnaire", "read"), ("questionnaire", "update"),
        ("risk", "create"), ("risk", "read"), ("risk", "update"), ("risk", "export"),
        ("compliance", "read"), ("compliance", "update"), ("compliance", "export"),
        ("incident", "create"), ("incident", "read"), ("incident", "update"),
        ("dsar", "create"), ("dsar", "read"), ("dsar", "update"),
        ("ropa", "create"), ("ropa", "read"), ("ropa", "update"),
        ("report", "read"), ("report", "export"),
        ("recommendation", "create"), ("recommendation", "read"), ("recommendation", "update"),
        ("user", "read"),
        ("organization", "read"),
        ("auth", "login"), ("auth", "logout"),
    ],
    "it_engineer": [
        ("dashboard", "read"),
        ("assessment", "read"),
        ("questionnaire", "read"), ("questionnaire", "update"),
        ("risk", "read"), ("risk", "update"),
        ("compliance", "read"), ("compliance", "update"),
        ("incident", "create"), ("incident", "read"), ("incident", "update"),
        ("dsar", "read"),
        ("recommendation", "read"), ("recommendation", "update"),
        ("report", "read"),
        ("auth", "login"), ("auth", "logout"),
    ],
    "auditor": [
        ("dashboard", "read"),
        ("assessment", "read"), ("assessment", "export"),
        ("questionnaire", "read"),
        ("risk", "read"), ("risk", "export"),
        ("compliance", "read"), ("compliance", "export"),
        ("incident", "read"), ("incident", "export"),
        ("dsar", "read"),
        ("ropa", "read"), ("ropa", "export"),
        ("report", "read"), ("report", "export"),
        ("recommendation", "read"),
        ("auth", "login"), ("auth", "logout"),
    ],
    "data_owner": [
        ("dashboard", "read"),
        ("assessment", "read"),
        ("questionnaire", "read"), ("questionnaire", "update"),
        ("risk", "read"),
        ("compliance", "read"),
        ("dsar", "read"),
        ("ropa", "read"),
        ("recommendation", "read"),
        ("auth", "login"), ("auth", "logout"),
    ],
}


def upgrade() -> None:
    conn = op.get_bind()

    # ------------------------------------------------------------------ #
    # Insert roles                                                         #
    # ------------------------------------------------------------------ #
    conn.execute(
        sa.text(
            "INSERT IGNORE INTO roles (id, role_name, description, is_system, created_at, updated_at) "
            "VALUES (:id, :role_name, :description, :is_system, NOW(), NOW())"
        ),
        ROLES,
    )

    # ------------------------------------------------------------------ #
    # Insert permissions                                                   #
    # ------------------------------------------------------------------ #
    perm_id = 1
    permissions = []
    for module, actions in MODULE_ACTIONS.items():
        for action in actions:
            permissions.append({
                "id": perm_id,
                "module": module,
                "action": action,
                "description": f"Can {action} {module} resources.",
            })
            perm_id += 1

    conn.execute(
        sa.text(
            "INSERT IGNORE INTO permissions (id, module, action, description, created_at, updated_at) "
            "VALUES (:id, :module, :action, :description, NOW(), NOW())"
        ),
        permissions,
    )

    # ------------------------------------------------------------------ #
    # Build permission lookup map                                          #
    # ------------------------------------------------------------------ #
    result = conn.execute(sa.text("SELECT id, module, action FROM permissions"))
    perm_map: dict = {(row[1], row[2]): row[0] for row in result}

    # ------------------------------------------------------------------ #
    # Insert role-permission assignments                                   #
    # ------------------------------------------------------------------ #
    # super_admin: all permissions
    sa_role_result = conn.execute(sa.text("SELECT id FROM roles WHERE role_name = 'super_admin'"))
    sa_role_id = sa_role_result.scalar()
    if sa_role_id:
        for perm in permissions:
            conn.execute(
                sa.text(
                    "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
                    "VALUES (:role_id, :perm_id)"
                ),
                {"role_id": sa_role_id, "perm_id": perm["id"]},
            )

    # Other roles
    for role_name, module_actions in ROLE_PERMISSIONS.items():
        role_result = conn.execute(
            sa.text("SELECT id FROM roles WHERE role_name = :name"),
            {"name": role_name},
        )
        role_id = role_result.scalar()
        if not role_id:
            continue
        for module, action in module_actions:
            perm_id_val = perm_map.get((module, action))
            if perm_id_val:
                conn.execute(
                    sa.text(
                        "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
                        "VALUES (:role_id, :perm_id)"
                    ),
                    {"role_id": role_id, "perm_id": perm_id_val},
                )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("DELETE FROM role_permissions"))
    conn.execute(sa.text("DELETE FROM permissions"))
    conn.execute(sa.text("DELETE FROM roles"))
