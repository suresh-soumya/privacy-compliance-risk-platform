"""
Seeds Module
============
Programmatic seed runner invoked by ``flask seed-db`` CLI command.

Seeds are designed to be idempotent — safe to run multiple times without
creating duplicate records.  Each seed function checks for existence before
inserting.
"""

from __future__ import annotations

import logging

import click

logger = logging.getLogger(__name__)


def run_seeds(force: bool = False) -> None:
    """
    Run all seed functions in dependency order.

    Parameters
    ----------
    force : bool
        When True, delete and re-insert all seed records.
        When False (default), skip records that already exist.
    """
    from app.extensions import db

    click.echo(click.style("▶  Running database seeds …", fg="cyan", bold=True))

    with db.session.begin_nested() if not force else _no_op_ctx():
        _seed_roles(db, force)
        _seed_permissions(db, force)
        _seed_role_permissions(db, force)

    db.session.commit()
    click.echo(click.style("✓  Seeds complete.", fg="green", bold=True))


# ---------------------------------------------------------------------------
# Individual seed functions
# ---------------------------------------------------------------------------


def _seed_roles(db, force: bool) -> None:
    """Seed the six system roles."""
    from app.models.role import Role

    roles_data = [
        {"role_name": "super_admin",       "description": "Full platform administrator.", "is_system": True},
        {"role_name": "dpo",               "description": "Data Protection Officer.", "is_system": True},
        {"role_name": "compliance_analyst","description": "Conducts assessments and manages risks.", "is_system": True},
        {"role_name": "it_engineer",       "description": "Manages technical controls and incidents.", "is_system": True},
        {"role_name": "auditor",           "description": "Read-only access for audit purposes.", "is_system": True},
        {"role_name": "data_owner",        "description": "Business-unit owner.", "is_system": True},
    ]

    created = 0
    for data in roles_data:
        existing = Role.query.filter_by(role_name=data["role_name"]).first()
        if existing and not force:
            continue
        if existing and force:
            db.session.delete(existing)
            db.session.flush()

        role = Role(**data)
        db.session.add(role)
        created += 1

    db.session.flush()
    click.echo(f"  Roles: {created} created / {len(roles_data) - created} skipped.")


def _seed_permissions(db, force: bool) -> None:
    """Seed all module × action permissions."""
    from app.models.role import Permission

    module_actions = {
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

    created = 0
    total = sum(len(v) for v in module_actions.values())

    for module, actions in module_actions.items():
        for action in actions:
            existing = Permission.query.filter_by(module=module, action=action).first()
            if existing and not force:
                continue
            if existing and force:
                db.session.delete(existing)
                db.session.flush()

            perm = Permission(
                module=module,
                action=action,
                description=f"Can {action} {module} resources.",
            )
            db.session.add(perm)
            created += 1

    db.session.flush()
    click.echo(f"  Permissions: {created} created / {total - created} skipped.")


def _seed_role_permissions(db, force: bool) -> None:
    """Assign permissions to roles per the RBAC matrix."""
    from app.models.role import Permission, Role

    # Fetch all roles and permissions into memory
    roles = {r.role_name: r for r in Role.query.all()}
    perms = {(p.module, p.action): p for p in Permission.query.all()}

    role_perm_matrix = {
        "super_admin": list(perms.keys()),  # all permissions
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

    assigned = 0
    for role_name, perm_tuples in role_perm_matrix.items():
        role = roles.get(role_name)
        if not role:
            logger.warning("Role '%s' not found during permission assignment.", role_name)
            continue

        for module, action in perm_tuples:
            perm = perms.get((module, action))
            if not perm:
                continue
            if perm not in role.permissions:
                role.permissions.append(perm)
                assigned += 1

    db.session.flush()
    click.echo(f"  Role-permissions: {assigned} assigned.")


# ---------------------------------------------------------------------------
# Context manager helper
# ---------------------------------------------------------------------------

from contextlib import contextmanager


@contextmanager
def _no_op_ctx():
    """No-op context manager used when force=True (no nested transaction)."""
    yield
