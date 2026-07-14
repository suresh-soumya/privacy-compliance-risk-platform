"""
Role & Permission Models
========================
Defines Role, Permission, and the many-to-many role_permissions association
table for the platform's RBAC (Role-Based Access Control) system.

Python enums:
  - RoleName         : Built-in system role names.
  - PermissionModule : Application module identifiers.
  - PermissionAction : CRUD + custom action identifiers.

Usage::

    from app.models.role import Role, Permission
    role = Role.query.filter_by(role_name=RoleName.DPO.value).first()
    can_edit = role.has_permission("assessments", "edit")
"""

from __future__ import annotations

import enum
from typing import Any, Dict, List

from sqlalchemy import Index, UniqueConstraint

from app.extensions import db
from app.models.base_model import BaseModel


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class RoleName(enum.Enum):
    """Built-in system role names."""

    SUPER_ADMIN = "super_admin"
    ORG_ADMIN = "org_admin"
    DPO = "dpo"
    PRIVACY_ANALYST = "privacy_analyst"
    AUDITOR = "auditor"
    DEPARTMENT_HEAD = "department_head"
    READ_ONLY = "read_only"


class PermissionModule(enum.Enum):
    """Application module identifiers used in permission checks."""

    USERS = "users"
    ORGANIZATIONS = "organizations"
    ASSESSMENTS = "assessments"
    RISKS = "risks"
    INCIDENTS = "incidents"
    DSARS = "dsars"
    ROPA = "ropa"
    CONTROLS = "controls"
    FRAMEWORKS = "frameworks"
    RECOMMENDATIONS = "recommendations"
    REPORTS = "reports"
    ANALYTICS = "analytics"
    AUDIT_LOGS = "audit_logs"
    SETTINGS = "settings"
    NOTIFICATIONS = "notifications"


class PermissionAction(enum.Enum):
    """CRUD and domain-specific action identifiers."""

    VIEW = "view"
    CREATE = "create"
    EDIT = "edit"
    DELETE = "delete"
    EXPORT = "export"
    APPROVE = "approve"
    ASSIGN = "assign"
    VERIFY = "verify"
    MANAGE = "manage"


# ---------------------------------------------------------------------------
# Association table — role_permissions
# ---------------------------------------------------------------------------

role_permissions = db.Table(
    "role_permissions",
    db.Column(
        "role_id",
        db.Integer,
        db.ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
        doc="FK to roles.id.",
    ),
    db.Column(
        "permission_id",
        db.Integer,
        db.ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
        doc="FK to permissions.id.",
    ),
)
"""Many-to-many association table linking roles to their granted permissions."""


# ---------------------------------------------------------------------------
# Permission Model
# ---------------------------------------------------------------------------


class Permission(BaseModel):
    """A single, granular permission granted to one or more roles.

    A permission is uniquely identified by the combination of ``module``
    and ``action`` (e.g. ``assessments.edit``).

    Columns
    -------
    module      : Application module the permission governs.
    action      : Specific action allowed within that module.
    description : Human-readable explanation of what this permission allows.
    """

    __tablename__ = "permissions"

    module = db.Column(
        db.String(64),
        nullable=False,
        doc="Application module this permission applies to.",
    )
    action = db.Column(
        db.String(64),
        nullable=False,
        doc="Action permitted within the module (e.g. 'view', 'edit').",
    )
    description = db.Column(
        db.String(512),
        nullable=True,
        doc="Human-readable description of what this permission allows.",
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    roles = db.relationship(
        "Role",
        secondary=role_permissions,
        back_populates="permissions",
        lazy="dynamic",
        doc="Roles that have been granted this permission.",
    )

    __table_args__ = (
        UniqueConstraint("module", "action", name="uq_permission_module_action"),
    )

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dictionary of this permission.

        Returns
        -------
        dict
        """
        data = super().to_dict()
        data["dotted"] = f"{self.module}.{self.action}"
        return data

    def __repr__(self) -> str:
        """Return a developer-friendly representation."""
        return f"<Permission id={self.id!r} {self.module!r}.{self.action!r}>"


# ---------------------------------------------------------------------------
# Role Model
# ---------------------------------------------------------------------------


class Role(BaseModel):
    """An RBAC role that groups a set of permissions.

    Roles are assigned to :class:`~app.models.user.User` instances and
    determine what actions they may perform within the application.

    Columns
    -------
    role_name   : Unique machine-readable name (see :class:`RoleName`).
    description : Human-readable explanation of the role's purpose.
    is_system   : When ``True`` this role is managed by the platform and
                  cannot be renamed or deleted by organization admins.
    """

    __tablename__ = "roles"

    role_name = db.Column(
        db.String(64),
        nullable=False,
        unique=True,
        doc="Unique machine-readable role identifier.",
    )
    description = db.Column(
        db.String(512),
        nullable=True,
        doc="Human-readable description of the role and its purpose.",
    )
    is_system = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        doc="When True, this role is managed by the platform (not editable).",
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    permissions = db.relationship(
        "Permission",
        secondary=role_permissions,
        back_populates="roles",
        lazy="joined",
        doc="Permissions granted to this role.",
    )
    users = db.relationship(
        "User",
        back_populates="role",
        foreign_keys="User.role_id",
        lazy="dynamic",
        doc="Users assigned to this role.",
    )

    __table_args__ = (
        Index("idx_role_name", "role_name"),
    )

    # ------------------------------------------------------------------
    # Domain helpers
    # ------------------------------------------------------------------

    def has_permission(self, module: str, action: str) -> bool:
        """Check whether this role has a specific permission.

        Parameters
        ----------
        module:
            Module name (e.g. ``"assessments"``).
        action:
            Action name (e.g. ``"edit"``).

        Returns
        -------
        bool
            ``True`` if the role holds a matching Permission record.
        """
        return any(
            p.module == module and p.action == action
            for p in self.permissions
        )

    def get_permission_strings(self) -> List[str]:
        """Return all permissions as ``"module.action"`` strings.

        Returns
        -------
        List[str]
            Sorted list of dotted permission strings.
        """
        return sorted(f"{p.module}.{p.action}" for p in self.permissions)

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dictionary of this role.

        Includes the list of granted permission strings.

        Returns
        -------
        dict
        """
        data = super().to_dict()
        data["permissions"] = self.get_permission_strings()
        return data

    def __repr__(self) -> str:
        """Return a developer-friendly representation."""
        return f"<Role id={self.id!r} role_name={self.role_name!r} is_system={self.is_system!r}>"
