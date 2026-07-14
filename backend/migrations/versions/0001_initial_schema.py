"""Initial schema — organizations, roles, permissions, users

Revision ID: 0001
Revises:
Create Date: 2026-06-29 08:45:00

Creates the four core identity tables that back the Phase 1 models:
  1. organizations
  2. roles
  3. permissions
  4. role_permissions  (association)
  5. users

All subsequent migrations depend on this revision.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # 1. organizations                                                     #
    # ------------------------------------------------------------------ #
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer().with_variant(sa.Integer, "mysql"), primary_key=True, autoincrement=True),
        sa.Column("org_name", sa.String(255), nullable=False),
        sa.Column("legal_name", sa.String(255), nullable=True),
        sa.Column(
            "entity_type",
            sa.Enum(
                "private_limited",
                "public_limited",
                "partnership",
                "llp",
                "sole_proprietorship",
                "ngo",
                "government",
                "other",
                name="entitytype",
            ),
            nullable=True,
        ),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column(
            "employee_range",
            sa.Enum(
                "1_10",
                "11_50",
                "51_200",
                "201_500",
                "501_1000",
                "1001_5000",
                "5001_plus",
                name="employeerange",
            ),
            nullable=True,
        ),
        sa.Column("country", sa.String(2), nullable=True, server_default="IN"),
        sa.Column("timezone", sa.String(50), nullable=True, server_default="Asia/Kolkata"),
        sa.Column("dpo_name", sa.String(255), nullable=True),
        sa.Column("dpo_email", sa.String(255), nullable=True),
        sa.Column("dpa_reg_number", sa.String(100), nullable=True),
        sa.Column("logo_s3_key", sa.String(500), nullable=True),
        sa.Column(
            "subscription",
            sa.Enum("free", "starter", "professional", "enterprise", name="subscriptiontier"),
            nullable=False,
            server_default="free",
        ),
        sa.Column("subscription_expiry", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_users", sa.SmallInteger(), nullable=False, server_default="5"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_org_active", "organizations", ["is_active"])
    op.create_index("idx_org_country", "organizations", ["country"])

    # ------------------------------------------------------------------ #
    # 2. roles                                                             #
    # ------------------------------------------------------------------ #
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("role_name", sa.String(50), nullable=False, unique=True),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # ------------------------------------------------------------------ #
    # 3. permissions                                                       #
    # ------------------------------------------------------------------ #
    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("module", sa.String(50), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("module", "action", name="uq_permission_module_action"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # ------------------------------------------------------------------ #
    # 4. role_permissions  (association)                                   #
    # ------------------------------------------------------------------ #
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("permission_id", sa.Integer(), sa.ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_index("idx_rp_role", "role_permissions", ["role_id"])
    op.create_index("idx_rp_permission", "role_permissions", ["permission_id"])

    # ------------------------------------------------------------------ #
    # 5. users                                                             #
    # ------------------------------------------------------------------ #
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("avatar_s3_key", sa.String(500), nullable=True),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("is_mfa_enabled", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_attempts", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_user_org", "users", ["org_id"])
    op.create_index("idx_user_email", "users", ["email"])
    op.create_index("idx_user_role", "users", ["role_id"])
    op.create_index("idx_user_active", "users", ["is_active"])


def downgrade() -> None:
    op.drop_table("users")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("organizations")
    # Drop custom ENUM types (MySQL drops them with the table; explicit for other DBs)
    op.execute("DROP TYPE IF EXISTS entitytype")
    op.execute("DROP TYPE IF EXISTS employeerange")
    op.execute("DROP TYPE IF EXISTS subscriptiontier")
