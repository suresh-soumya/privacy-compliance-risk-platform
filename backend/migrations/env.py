"""
Alembic env.py
==============
Alembic migration environment script for Flask-Migrate.

This file is executed by Alembic during ``flask db migrate`` and
``flask db upgrade``. It imports all SQLAlchemy models so they are
registered with ``db.metadata`` before Alembic compares against the
live database schema.

Adding new models
-----------------
Import the new model in ``app/models/__init__.py``. This file imports
``app.models`` which triggers the registration automatically.
"""

from __future__ import annotations

import logging
from logging.config import fileConfig

from alembic import context
from flask import current_app

# ---------------------------------------------------------------------------
# Alembic Config object — gives access to alembic.ini values
# ---------------------------------------------------------------------------
config = context.config

# Interpret the config file for Python logging if present
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

logger = logging.getLogger("alembic.env")


# ---------------------------------------------------------------------------
# Import all models so SQLAlchemy knows about them
# ---------------------------------------------------------------------------
from app.extensions import db  # noqa: E402
import app.models  # noqa: E402, F401  — registers all models with metadata

target_metadata = db.metadata


# ---------------------------------------------------------------------------
# Helper: read DB URL from the Flask application config
# ---------------------------------------------------------------------------


def get_url() -> str:
    """Return the SQLAlchemy database URI from the Flask application config."""
    return current_app.config.get(
        "SQLALCHEMY_DATABASE_URI",
        config.get_main_option("sqlalchemy.url"),
    )


# ---------------------------------------------------------------------------
# Offline migrations  (no live DB connection)
# ---------------------------------------------------------------------------


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    Generates SQL scripts without requiring a live database connection.
    Useful for generating migration scripts to run manually.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# ---------------------------------------------------------------------------
# Online migrations  (live DB connection)
# ---------------------------------------------------------------------------


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    Connects to the database and applies migrations in a transaction.
    This is the standard mode used by ``flask db upgrade``.
    """
    # Flask-Migrate wraps Alembic and provides the connection via the
    # current Flask application context.
    connectable = current_app.extensions["migrate"].db.engine

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            # MySQL-safe: avoid locks on large tables during schema changes
            transaction_per_migration=True,
        )

        with context.begin_transaction():
            context.run_migrations()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
