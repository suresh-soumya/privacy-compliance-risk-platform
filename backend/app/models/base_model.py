"""
Base Model
==========
Abstract base class for all SQLAlchemy models in the Privacy Compliance & Risk
Assessment Platform.

Provides shared fields, mixins, and utility methods used across every model:
  - TimestampMixin   : created_at / updated_at auto-managed timestamps
  - SoftDeleteMixin  : soft-delete via deleted_at + is_deleted property
  - AuditableMixin   : to_audit_dict() for JSON-serialisable snapshots
  - BaseModel        : concrete abstract base wiring everything together

Usage::

    from app.models.base_model import BaseModel
    from app.extensions import db

    class MyModel(BaseModel):
        __tablename__ = "my_table"
        name = db.Column(db.String(255), nullable=False)
"""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional, Type, TypeVar

from app.extensions import db

T = TypeVar("T", bound="BaseModel")


# ---------------------------------------------------------------------------
# Mixins
# ---------------------------------------------------------------------------


class TimestampMixin:
    """Mixin that adds ``created_at`` and ``updated_at`` columns.

    Both columns are managed automatically by the database server
    (``server_default``) and by SQLAlchemy's ``onupdate`` hook so they stay
    accurate even when rows are modified outside the ORM.
    """

    created_at = db.Column(
        db.DateTime(timezone=True),
        server_default=db.func.now(),
        nullable=False,
        doc="Timestamp when the record was first created (UTC).",
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        server_default=db.func.now(),
        onupdate=db.func.now(),
        nullable=False,
        doc="Timestamp when the record was last modified (UTC).",
    )


class SoftDeleteMixin:
    """Mixin that supports soft-deletion via a ``deleted_at`` nullable timestamp.

    A record is considered *deleted* when ``deleted_at`` is not ``None``.
    The actual database row is never removed, preserving audit history.
    """

    deleted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        default=None,
        doc="Timestamp when the record was soft-deleted (NULL = active).",
    )

    @property
    def is_deleted(self) -> bool:
        """Return ``True`` if this record has been soft-deleted."""
        return self.deleted_at is not None

    def soft_delete(self, commit: bool = True) -> None:
        """Mark this record as deleted by setting ``deleted_at``.

        Parameters
        ----------
        commit:
            When ``True`` (default) the change is immediately committed.
        """
        self.deleted_at = datetime.datetime.utcnow()
        db.session.add(self)
        if commit:
            db.session.commit()

    def restore(self, commit: bool = True) -> None:
        """Undo a soft-delete by clearing ``deleted_at``.

        Parameters
        ----------
        commit:
            When ``True`` (default) the change is immediately committed.
        """
        self.deleted_at = None
        db.session.add(self)
        if commit:
            db.session.commit()


class AuditableMixin:
    """Mixin that provides a JSON-serialisable snapshot of a model instance."""

    _AUDIT_EXCLUDE: tuple = ("password_hash", "totp_secret")

    def to_audit_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dictionary of the current record state.

        Sensitive columns listed in ``_AUDIT_EXCLUDE`` are omitted.

        Returns
        -------
        dict
            Column-name to value mapping. ``datetime`` objects are
            converted to ISO-8601 strings.
        """
        result: Dict[str, Any] = {}
        for col in self.__table__.columns:
            if col.name in self._AUDIT_EXCLUDE:
                continue
            value = getattr(self, col.name)
            if isinstance(value, datetime.datetime):
                value = value.isoformat()
            elif isinstance(value, datetime.date):
                value = value.isoformat()
            result[col.name] = value
        return result


# ---------------------------------------------------------------------------
# BaseModel
# ---------------------------------------------------------------------------


class BaseModel(TimestampMixin, SoftDeleteMixin, AuditableMixin, db.Model):
    """Abstract base class inherited by every ORM model in the platform.

    Provides:
      * Auto-incrementing integer primary key ``id``.
      * ``created_at`` / ``updated_at`` timestamps.
      * Soft-delete support.
      * Audit snapshot.
      * ``save()``, ``delete()``, ``to_dict()``, ``find_by_id()``, ``find_all()``
        convenience helpers.

    All concrete models **must** declare ``__tablename__`` explicitly.
    """

    __abstract__ = True

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True,
        doc="Surrogate primary key — auto-incrementing integer.",
    )

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def save(self, commit: bool = True) -> "BaseModel":
        """Persist this instance to the database.

        Parameters
        ----------
        commit:
            When ``True`` (default) immediately commits the session.

        Returns
        -------
        BaseModel
            ``self``, allowing chaining.
        """
        db.session.add(self)
        if commit:
            db.session.commit()
        return self

    def delete(self, hard: bool = False, commit: bool = True) -> None:
        """Delete this record (soft by default).

        Parameters
        ----------
        hard:
            When ``True`` the row is permanently removed from the DB.
        commit:
            When ``True`` (default) commits immediately.
        """
        if hard:
            db.session.delete(self)
        else:
            self.soft_delete(commit=False)
        if commit:
            db.session.commit()

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dictionary representation.

        Subclasses should override this to include computed properties.

        Returns
        -------
        dict
            Mapping of column names to Python-native values.
        """
        result: Dict[str, Any] = {}
        for col in self.__table__.columns:
            value = getattr(self, col.name)
            if isinstance(value, datetime.datetime):
                value = value.isoformat()
            elif isinstance(value, datetime.date):
                value = value.isoformat()
            result[col.name] = value
        return result

    # ------------------------------------------------------------------
    # Class-level query helpers
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls: Type[T], record_id: int) -> Optional[T]:
        """Look up a non-deleted record by primary key.

        Parameters
        ----------
        record_id:
            Integer primary key value.

        Returns
        -------
        Optional[T]
            The matching instance, or ``None`` if not found.
        """
        return cls.query.filter_by(id=record_id, deleted_at=None).first()

    @classmethod
    def find_all(cls: Type[T], include_deleted: bool = False) -> List[T]:
        """Return all records for this model.

        Parameters
        ----------
        include_deleted:
            When ``True`` soft-deleted records are included.

        Returns
        -------
        List[T]
            List of model instances.
        """
        if include_deleted:
            return cls.query.all()
        return cls.query.filter_by(deleted_at=None).all()

    def __repr__(self) -> str:
        """Return a developer-friendly string representation."""
        return f"<{self.__class__.__name__} id={self.id!r}>"
