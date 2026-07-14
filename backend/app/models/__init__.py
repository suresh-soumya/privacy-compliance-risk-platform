"""
Models Package
==============
Re-exports every SQLAlchemy model so that:
  1. Alembic's ``env.py`` can import all models via ``from app.models import *``
     and have them registered with ``db.metadata``.
  2. Application code can use ``from app.models import User, Organization``.

Add new model imports here as each module is created in later phases.
"""

from __future__ import annotations

# Phase 1 — core identity models (already on disk)
from app.models.base_model import BaseModel  # noqa: F401
from app.models.organization import Organization  # noqa: F401
from app.models.role import Permission, Role, role_permissions  # noqa: F401
from app.models.user import User  # noqa: F401

__all__ = [
    "BaseModel",
    "Organization",
    "Permission",
    "Role",
    "role_permissions",
    "User",
]
