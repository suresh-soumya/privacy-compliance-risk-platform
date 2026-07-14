"""
Organization Model
==================
Represents a tenant/client organization within the Privacy Compliance &
Risk Assessment Platform.

Each organization is an isolated tenant that owns all compliance data
(users, assessments, risks, incidents, DSARs, etc.).

Python enums defined here:
  - EntityType      : legal entity classification
  - EmployeeRange   : headcount band
  - SubscriptionTier: plan level
"""

from __future__ import annotations

import datetime
import enum
from typing import Any, Dict, Optional

from sqlalchemy import Index

from app.extensions import db
from app.models.base_model import BaseModel


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class EntityType(enum.Enum):
    """Legal entity classification for an organization."""

    PRIVATE_LIMITED = "private_limited"
    PUBLIC_LIMITED = "public_limited"
    LLP = "llp"
    PARTNERSHIP = "partnership"
    SOLE_PROPRIETOR = "sole_proprietor"
    NGO = "ngo"
    GOVERNMENT = "government"
    OTHER = "other"


class EmployeeRange(enum.Enum):
    """Headcount band for an organization."""

    RANGE_1_10 = "1-10"
    RANGE_11_50 = "11-50"
    RANGE_51_200 = "51-200"
    RANGE_201_500 = "201-500"
    RANGE_501_1000 = "501-1000"
    RANGE_1001_5000 = "1001-5000"
    RANGE_5001_PLUS = "5001+"


class SubscriptionTier(enum.Enum):
    """Platform subscription plan."""

    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


class Organization(BaseModel):
    """Tenant organization record.

    Every resource in the platform (User, Assessment, Risk, Incident, DSAR,
    ProcessingActivity, Recommendation, AuditLog …) is scoped to exactly one
    Organization via a foreign key.

    Columns
    -------
    org_name        : Short trading / brand name.
    legal_name      : Full registered legal name.
    entity_type     : Legal structure (see :class:`EntityType`).
    industry        : Industry sector free-text (e.g. "Financial Services").
    employee_range  : Headcount band (see :class:`EmployeeRange`).
    country         : ISO 3166-1 alpha-2 country code (e.g. "IN", "GB").
    timezone        : IANA timezone name (e.g. "Asia/Kolkata").
    dpo_name        : Data Protection Officer display name.
    dpo_email       : DPO contact email address.
    dpa_reg_number  : Registration number with data protection authority.
    logo_s3_key     : S3 object key for the organization logo image.
    subscription    : Current plan (see :class:`SubscriptionTier`).
    subscription_expiry : Date the current subscription expires.
    max_users       : Maximum number of active user seats permitted.
    is_active       : Whether the organization account is enabled.
    """

    __tablename__ = "organizations"

    # ------------------------------------------------------------------
    # Columns
    # ------------------------------------------------------------------

    org_name = db.Column(
        db.String(255),
        nullable=False,
        doc="Short trading / brand name of the organization.",
    )
    legal_name = db.Column(
        db.String(512),
        nullable=True,
        doc="Full registered legal name.",
    )
    entity_type = db.Column(
        db.Enum(EntityType),
        nullable=True,
        doc="Legal entity type (see EntityType enum).",
    )
    industry = db.Column(
        db.String(128),
        nullable=True,
        doc="Industry sector (free-text).",
    )
    employee_range = db.Column(
        db.Enum(EmployeeRange),
        nullable=True,
        doc="Approximate headcount band.",
    )
    country = db.Column(
        db.String(2),
        nullable=True,
        index=True,
        doc="ISO 3166-1 alpha-2 country code.",
    )
    timezone = db.Column(
        db.String(64),
        nullable=False,
        default="UTC",
        doc="IANA timezone name used for deadline calculations.",
    )
    dpo_name = db.Column(
        db.String(255),
        nullable=True,
        doc="Data Protection Officer display name.",
    )
    dpo_email = db.Column(
        db.String(320),
        nullable=True,
        doc="DPO contact email address.",
    )
    dpa_reg_number = db.Column(
        db.String(128),
        nullable=True,
        doc="Data Protection Authority registration number.",
    )
    logo_s3_key = db.Column(
        db.String(512),
        nullable=True,
        doc="S3 object key for the organization logo.",
    )
    subscription = db.Column(
        db.Enum(SubscriptionTier),
        nullable=False,
        default=SubscriptionTier.FREE,
        doc="Current subscription tier.",
    )
    subscription_expiry = db.Column(
        db.Date,
        nullable=True,
        doc="Date on which the current subscription expires.",
    )
    max_users = db.Column(
        db.SmallInteger,
        nullable=False,
        default=5,
        doc="Maximum number of active user seats allowed.",
    )
    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        index=True,
        doc="Whether this organization account is currently enabled.",
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    users = db.relationship(
        "User",
        back_populates="organization",
        foreign_keys="User.org_id",
        lazy="dynamic",
        doc="All user accounts belonging to this organization.",
    )
    # assessments = db.relationship(
    #     "Assessment",
    #     back_populates="organization",
    #     foreign_keys="Assessment.org_id",
    #     lazy="dynamic",
    #     doc="Privacy / DPIA assessments owned by this organization.",
    # )
    # risks = db.relationship(
    #     "Risk",
    #     back_populates="organization",
    #     foreign_keys="Risk.org_id",
    #     lazy="dynamic",
    #     doc="Risk register entries for this organization.",
    # )
    # incidents = db.relationship(
    #     "Incident",
    #     back_populates="organization",
    #     foreign_keys="Incident.org_id",
    #     lazy="dynamic",
    #     doc="Incident / breach records for this organization.",
    # )
    # dsars = db.relationship(
    #     "Dsar",
    #     back_populates="organization",
    #     foreign_keys="Dsar.org_id",
    #     lazy="dynamic",
    #     doc="Data Subject Access Requests received by this organization.",
    # )
    # processing_activities = db.relationship(
    #     "ProcessingActivity",
    #     back_populates="organization",
    #     foreign_keys="ProcessingActivity.org_id",
    #     lazy="dynamic",
    #     doc="Record of Processing Activities (RoPA) for this organization.",
    # )
    # recommendations = db.relationship(
    #     "Recommendation",
    #     back_populates="organization",
    #     foreign_keys="Recommendation.org_id",
    #     lazy="dynamic",
    #     doc="Remediation recommendations assigned to this organization.",
    # )
    # audit_logs = db.relationship(
    #     "AuditLog",
    #     back_populates="organization",
    #     foreign_keys="AuditLog.org_id",
    #     lazy="dynamic",
    #     doc="Immutable audit trail entries for this organization.",
    # )
    # compliance_score_snapshots = db.relationship(
    #     "ComplianceScoreSnapshot",
    #     back_populates="organization",
    #     foreign_keys="ComplianceScoreSnapshot.org_id",
    #     lazy="dynamic",
    #     doc="Historical compliance score snapshots.",
    # )
    # kpi_history = db.relationship(
    #     "KpiHistory",
    #     back_populates="organization",
    #     foreign_keys="KpiHistory.org_id",
    #     lazy="dynamic",
    #     doc="Historical KPI metric records.",
    # )

    # ------------------------------------------------------------------
    # Indexes
    # ------------------------------------------------------------------

    __table_args__ = (
        Index("idx_org_active", "is_active"),
        Index("idx_org_country", "country"),
    )

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_subscription_active(self) -> bool:
        """Return ``True`` if the subscription has not yet expired.

        When ``subscription_expiry`` is ``None`` (e.g. unlimited enterprise
        agreements) the subscription is treated as perpetually active.

        Returns
        -------
        bool
        """
        if self.subscription_expiry is None:
            return True
        return datetime.date.today() <= self.subscription_expiry

    @property
    def days_until_expiry(self) -> Optional[int]:
        """Return the number of calendar days until subscription expiry.

        Returns
        -------
        Optional[int]
            Positive = days remaining, 0 = expires today, negative = expired,
            ``None`` = no expiry date set.
        """
        if self.subscription_expiry is None:
            return None
        delta = self.subscription_expiry - datetime.date.today()
        return delta.days

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dictionary of this organization.

        Adds computed properties ``is_subscription_active`` and
        ``days_until_expiry`` to the base column values.

        Returns
        -------
        dict
        """
        data = super().to_dict()
        data["entity_type"] = self.entity_type.value if self.entity_type else None
        data["employee_range"] = self.employee_range.value if self.employee_range else None
        data["subscription"] = self.subscription.value if self.subscription else None
        data["is_subscription_active"] = self.is_subscription_active
        data["days_until_expiry"] = self.days_until_expiry
        return data

    def __repr__(self) -> str:
        """Return a developer-friendly representation."""
        return (
            f"<Organization id={self.id!r} org_name={self.org_name!r} "
            f"subscription={self.subscription.value if self.subscription else None!r}>"
        )
