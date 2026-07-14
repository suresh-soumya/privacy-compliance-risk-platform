"""
User Model
==========
Platform user account model.

Each user belongs to exactly one :class:`~app.models.organization.Organization`
and is assigned a single :class:`~app.models.role.Role` that governs their
permissions throughout the application.

Security design decisions
-------------------------
* Passwords are **never** stored here — only bcrypt hashes.
* ``check_password`` uses a lazy import of ``bcrypt`` to avoid a hard
  dependency at module import time (bcrypt can be slow to load).
* ``set_password`` only validates strength requirements; the hash is
  computed and stored by the service / view layer.
* MFA / session / password-history records live in separate models to
  keep this table narrow and auditable.
"""

from __future__ import annotations

import datetime
import enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Index

from app.extensions import db
from app.models.base_model import BaseModel


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class UserStatus(enum.Enum):
    """Account status labels (derived from column values, not a stored column)."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    LOCKED = "locked"


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


class User(BaseModel):
    """A human user account within the platform.

    Columns
    -------
    org_id           : FK to :class:`~app.models.organization.Organization`.
    role_id          : FK to :class:`~app.models.role.Role`.
    first_name       : Given name.
    last_name        : Family name.
    email            : Unique login email address.
    password_hash    : bcrypt hash of the user's current password.
    avatar_s3_key    : S3 object key for the user's profile photo.
    phone            : Optional contact phone number.
    is_active        : Whether the account is enabled.
    is_mfa_enabled   : Whether TOTP-based MFA is turned on.
    email_verified   : Whether the user has clicked their verification link.
    last_login_at    : Timestamp of most recent successful authentication.
    failed_attempts  : Running count of consecutive failed login attempts.
    locked_until     : Timestamp until which the account is locked (nullable).
    created_by       : FK self-ref — ID of the user who created this account.
    """

    __tablename__ = "users"

    # ------------------------------------------------------------------
    # Columns
    # ------------------------------------------------------------------

    org_id = db.Column(
        db.Integer,
        db.ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        doc="Organization this user belongs to.",
    )
    role_id = db.Column(
        db.Integer,
        db.ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        doc="Role that determines this user's permissions.",
    )
    first_name = db.Column(
        db.String(128),
        nullable=False,
        doc="User's given / first name.",
    )
    last_name = db.Column(
        db.String(128),
        nullable=False,
        doc="User's family / last name.",
    )
    email = db.Column(
        db.String(320),
        nullable=False,
        unique=True,
        doc="Login email address — must be globally unique.",
    )
    password_hash = db.Column(
        db.String(255),
        nullable=True,
        doc="bcrypt hash of the user's current password.",
    )
    avatar_s3_key = db.Column(
        db.String(512),
        nullable=True,
        doc="S3 object key for the user's profile photo.",
    )
    phone = db.Column(
        db.String(32),
        nullable=True,
        doc="Optional contact phone number (E.164 format recommended).",
    )
    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        doc="Whether this account is currently enabled.",
    )
    is_mfa_enabled = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        doc="Whether TOTP-based multi-factor authentication is active.",
    )
    email_verified = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        doc="Whether the user has verified their email address.",
    )
    last_login_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        doc="Timestamp of the most recent successful login.",
    )
    failed_attempts = db.Column(
        db.SmallInteger,
        nullable=False,
        default=0,
        doc="Consecutive failed login attempts since last success.",
    )
    locked_until = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        doc="Account is locked until this UTC timestamp (NULL = not locked).",
    )
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="ID of the user who created this account (self-ref FK).",
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    organization = db.relationship(
        "Organization",
        back_populates="users",
        foreign_keys=[org_id],
        lazy="joined",
        doc="Organization this user belongs to.",
    )
    role = db.relationship(
        "Role",
        back_populates="users",
        foreign_keys=[role_id],
        lazy="joined",
        doc="Role determining this user's permissions.",
    )
    # mfa_configuration = db.relationship(
    #     "MfaConfiguration",
    #     back_populates="user",
    #     foreign_keys="MfaConfiguration.user_id",
    #     uselist=False,
    #     lazy="select",
    #     doc="TOTP MFA configuration record (one-to-one).",
    # )
    # sessions = db.relationship(
    #     "UserSession",
    #     back_populates="user",
    #     foreign_keys="UserSession.user_id",
    #     lazy="dynamic",
    #     doc="Active and historical browser sessions.",
    # )
    # password_history = db.relationship(
    #     "PasswordHistory",
    #     back_populates="user",
    #     foreign_keys="PasswordHistory.user_id",
    #     lazy="dynamic",
    #     order_by="PasswordHistory.created_at.desc()",
    #     doc="Historical bcrypt hashes (for reuse prevention).",
    # )
    # notifications = db.relationship(
    #     "Notification",
    #     back_populates="user",
    #     foreign_keys="Notification.user_id",
    #     lazy="dynamic",
    #     doc="In-app notifications directed at this user.",
    # )
    created_by_user = db.relationship(
        "User",
        remote_side="User.id",
        foreign_keys=[created_by],
        lazy="select",
        doc="The user who created this account (self-referential).",
    )

    # ------------------------------------------------------------------
    # Indexes
    # ------------------------------------------------------------------

    __table_args__ = (
        Index("idx_user_org", "org_id"),
        Index("idx_user_email", "email"),
        Index("idx_user_role", "role_id"),
        Index("idx_user_active", "is_active"),
    )

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def full_name(self) -> str:
        """Return the user's full display name.

        Returns
        -------
        str
            ``"First Last"`` format.
        """
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_locked(self) -> bool:
        """Return ``True`` if the account is currently locked.

        Checks both ``is_active`` and ``locked_until`` timestamp.

        Returns
        -------
        bool
        """
        if not self.is_active:
            return True
        if self.locked_until is None:
            return False
        return datetime.datetime.utcnow() < self.locked_until.replace(tzinfo=None)

    @property
    def display_role(self) -> Optional[str]:
        """Return a human-readable role name.

        Returns
        -------
        Optional[str]
            Role's ``role_name`` string, or ``None`` if no role is assigned.
        """
        if self.role:
            return self.role.role_name
        return None

    # ------------------------------------------------------------------
    # Authentication helpers
    # ------------------------------------------------------------------

    def check_password(self, password: str) -> bool:
        """Verify a plaintext password against the stored hash.

        Uses a lazy import of ``flask_bcrypt`` / ``bcrypt`` to avoid loading
        the heavy C extension at module import time.

        Parameters
        ----------
        password:
            The plaintext password submitted by the user.

        Returns
        -------
        bool
            ``True`` if the password matches, ``False`` otherwise.
        """
        if not self.password_hash or not password:
            return False
        try:
            import bcrypt as _bcrypt  # lazy import

            return _bcrypt.checkpw(
                password.encode("utf-8"),
                self.password_hash.encode("utf-8"),
            )
        except Exception:
            return False

    def set_password(self, password: str) -> None:
        """Validate password strength and set the hashed password on this user.

        Raises ``ValueError`` if the password does not meet requirements.
        The hash is computed here using bcrypt and stored on the instance;
        callers must then call ``save()`` to persist it.

        Parameters
        ----------
        password:
            Plaintext password proposed by the user.

        Raises
        ------
        ValueError
            When the password fails minimum strength requirements.
        """
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not any(c.isupper() for c in password):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(c.islower() for c in password):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not any(c.isdigit() for c in password):
            raise ValueError("Password must contain at least one digit.")
        special_chars = set("!@#$%^&*()_+-=[]{}|;':\",./<>?")
        if not any(c in special_chars for c in password):
            raise ValueError("Password must contain at least one special character.")
        import bcrypt as _bcrypt  # lazy import

        hashed = _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt(rounds=12))
        self.password_hash = hashed.decode("utf-8")

    def increment_failed_attempts(self, commit: bool = True) -> None:
        """Increment the failed login attempt counter.

        Parameters
        ----------
        commit:
            When ``True`` persists immediately.
        """
        self.failed_attempts = (self.failed_attempts or 0) + 1
        db.session.add(self)
        if commit:
            db.session.commit()

    def reset_failed_attempts(self, commit: bool = True) -> None:
        """Reset the failed login attempt counter to zero.

        Parameters
        ----------
        commit:
            When ``True`` persists immediately.
        """
        self.failed_attempts = 0
        db.session.add(self)
        if commit:
            db.session.commit()

    def lock_account(self, minutes: int = 15, commit: bool = True) -> None:
        """Lock the account for ``minutes`` minutes.

        Parameters
        ----------
        minutes:
            Number of minutes from now to lock the account. Defaults to 15.
        commit:
            When ``True`` persists immediately.
        """
        self.locked_until = datetime.datetime.utcnow() + datetime.timedelta(minutes=minutes)
        db.session.add(self)
        if commit:
            db.session.commit()

    def record_login(self, commit: bool = True) -> None:
        """Update ``last_login_at`` and reset failure counters on success.

        Parameters
        ----------
        commit:
            When ``True`` persists immediately.
        """
        self.last_login_at = datetime.datetime.utcnow()
        self.failed_attempts = 0
        self.locked_until = None
        db.session.add(self)
        if commit:
            db.session.commit()

    def get_permissions(self) -> List[str]:
        """Return the full list of granted permission strings.

        Returns
        -------
        List[str]
            Each element is a ``"module.action"`` string derived from the
            user's assigned role.  Returns an empty list when no role is set.
        """
        if not self.role:
            return []
        return self.role.get_permission_strings()

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dictionary of this user.

        Excludes ``password_hash``.  Adds ``full_name``, ``is_locked``,
        ``display_role``, and ``permissions``.

        Returns
        -------
        dict
        """
        data = super().to_dict()
        data.pop("password_hash", None)
        data["full_name"] = self.full_name
        data["is_locked"] = self.is_locked
        data["display_role"] = self.display_role
        data["permissions"] = self.get_permissions()
        return data

    def __repr__(self) -> str:
        """Return a developer-friendly representation."""
        return (
            f"<User id={self.id!r} email={self.email!r} "
            f"org_id={self.org_id!r} role={self.display_role!r}>"
        )
