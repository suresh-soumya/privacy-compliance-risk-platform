"""
PCRAP Application Factory
==========================
Creates and fully configures a Flask application instance.

Usage::

    # Standard (production/dev)
    from app import create_app
    app = create_app()           # defaults to FLASK_ENV or 'development'

    # Explicit environment
    app = create_app('production')

    # Testing
    app = create_app('testing')

Design
------
* Uses the Application Factory pattern so the app can be created
  multiple times (e.g., in tests) without global state conflicts.
* All extensions are initialised via ``init_extensions()`` in
  ``app.extensions`` — never directly here.
* All blueprints are registered via ``register_blueprints()`` in
  ``app.api``.
* CLI commands are registered via ``register_commands()``.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

from dotenv import load_dotenv
from flask import Flask, jsonify

# Load .env before anything else reads os.environ
load_dotenv()

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app(config_name: Optional[str] = None) -> Flask:
    """
    Create and return a configured Flask application instance.

    Parameters
    ----------
    config_name : str, optional
        One of ``'development'``, ``'testing'``, ``'production'`` (or their
        short aliases ``'dev'``, ``'test'``, ``'prod'``).
        When *None*, falls back to the ``FLASK_ENV`` environment variable,
        then to ``'development'``.

    Returns
    -------
    Flask
        Fully configured application ready to serve requests.
    """
    # Resolve config name from environment if not explicitly supplied
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    # ------------------------------------------------------------------ #
    # 1. Create the Flask instance                                         #
    # ------------------------------------------------------------------ #
    app = Flask(__name__, instance_relative_config=False)

    # ------------------------------------------------------------------ #
    # 2. Load configuration                                                #
    # ------------------------------------------------------------------ #
    from app.config import config_by_name

    config_obj = config_by_name.get(config_name)
    if config_obj is None:
        raise ValueError(
            f"Unknown config name '{config_name}'. "
            f"Valid options: {list(config_by_name.keys())}"
        )
    app.config.from_object(config_obj)

    # Expose ENV in app.config (used by health endpoint)
    app.config["ENV"] = config_name

    # ------------------------------------------------------------------ #
    # 3. Configure logging                                                 #
    # ------------------------------------------------------------------ #
    _configure_logging(app)
    logger.info("Starting PCRAP in '%s' environment.", config_name)

    # ------------------------------------------------------------------ #
    # 4. Initialise extensions (db, jwt, cache, limiter, cors, mail …)    #
    # ------------------------------------------------------------------ #
    from app.extensions import init_extensions

    init_extensions(app)

    # ------------------------------------------------------------------ #
    # 5. Register API blueprints                                           #
    # ------------------------------------------------------------------ #
    from app.api import register_blueprints

    register_blueprints(app)

    # ------------------------------------------------------------------ #
    # 6. Register global error handlers                                    #
    # ------------------------------------------------------------------ #
    _register_error_handlers(app)

    # ------------------------------------------------------------------ #
    # 7. Register CLI commands                                             #
    # ------------------------------------------------------------------ #
    _register_commands(app)

    # ------------------------------------------------------------------ #
    # 8. Shell context processor                                           #
    # ------------------------------------------------------------------ #
    @app.shell_context_processor
    def make_shell_context() -> dict:
        """Expose db and models in ``flask shell``."""
        from app.extensions import db as _db
        from app.models import Organization, Role, User

        return {
            "db": _db,
            "User": User,
            "Organization": Organization,
            "Role": Role,
        }

    logger.info("Application factory complete — PCRAP is ready.")
    return app


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _configure_logging(app: Flask) -> None:
    """Configure Python's logging based on the app config."""
    from app.config import LOG_LEVEL_MAP

    log_level_str: str = app.config.get("LOG_LEVEL", "INFO").upper()
    log_level: int = LOG_LEVEL_MAP.get(log_level_str, logging.INFO)

    # LOG_FORMAT may be a style keyword ("json", "plain") or an actual
    # logging format string.  Only use it verbatim when it contains '%('.
    log_format_cfg = app.config.get("LOG_FORMAT", "")
    if log_format_cfg and "%(" in log_format_cfg:
        fmt = log_format_cfg
    else:
        fmt = "%(asctime)s [%(levelname)s] %(name)s — %(message)s"

    logging.basicConfig(
        level=log_level,
        format=fmt,
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    # Quiet noisy third-party loggers in production
    if not app.debug:
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
        logging.getLogger("alembic").setLevel(logging.WARNING)
        logging.getLogger("urllib3").setLevel(logging.WARNING)

    app.logger.setLevel(log_level)


def _register_error_handlers(app: Flask) -> None:
    """Register global HTTP error handlers that return JSON responses."""
    from app.utils.exceptions import AppError
    from app.utils.response import error_response

    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        """Handle all custom AppError subclasses uniformly."""
        return error_response(
            error_code=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details if hasattr(exc, "details") else None,
        )

    @app.errorhandler(400)
    def bad_request(exc):
        return error_response("BAD_REQUEST", "Bad request.", 400)

    @app.errorhandler(404)
    def not_found(exc):
        return error_response("NOT_FOUND", "The requested resource was not found.", 404)

    @app.errorhandler(405)
    def method_not_allowed(exc):
        return error_response(
            "METHOD_NOT_ALLOWED",
            "HTTP method not allowed on this endpoint.",
            405,
        )

    @app.errorhandler(422)
    def unprocessable_entity(exc):
        return error_response(
            "UNPROCESSABLE_ENTITY",
            "Request could not be processed.",
            422,
        )

    @app.errorhandler(429)
    def too_many_requests(exc):
        return error_response(
            "RATE_LIMIT_EXCEEDED",
            "Too many requests. Please slow down.",
            429,
        )

    @app.errorhandler(500)
    def internal_error(exc):
        app.logger.exception("Unhandled server error: %s", exc)
        return error_response(
            "INTERNAL_SERVER_ERROR",
            "An unexpected error occurred. Please try again later.",
            500,
        )


def _register_commands(app: Flask) -> None:
    """Register custom Flask CLI commands."""
    import click

    @app.cli.command("seed-db")
    @click.option("--force", is_flag=True, default=False, help="Re-seed even if data exists.")
    def seed_db(force: bool):
        """Seed reference data: roles, permissions, frameworks, controls."""
        from app.seeds import run_seeds
        run_seeds(force=force)

    @app.cli.command("create-admin")
    @click.option("--email", prompt="Admin email", help="Email address for the admin.")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    @click.option("--first-name", prompt="First name", default="Admin")
    @click.option("--last-name", prompt="Last name", default="User")
    @click.option("--org-name", prompt="Organisation name", default="Platform Admin")
    def create_admin(email: str, password: str, first_name: str, last_name: str, org_name: str):
        """Create the first super_admin user interactively."""
        from app.extensions import db
        from app.models import Organization, Role, User
        from app.utils.security import hash_password, validate_password_strength

        strength = validate_password_strength(password)
        if not strength["valid"]:
            click.echo(click.style("Password too weak:", fg="red"))
            for err in strength["errors"]:
                click.echo(f"  • {err}")
            raise SystemExit(1)

        if User.query.filter_by(email=email.lower()).first():
            click.echo(click.style(f"User {email} already exists.", fg="yellow"))
            return

        org = Organization.query.filter_by(org_name=org_name).first()
        if not org:
            org = Organization(org_name=org_name, legal_name=org_name, is_active=True)
            db.session.add(org)
            db.session.flush()

        role = Role.query.filter_by(role_name="super_admin").first()

        user = User(
            org_id=org.id,
            role_id=role.id if role else None,
            first_name=first_name,
            last_name=last_name,
            email=email.lower(),
            password_hash=hash_password(password),
            is_active=True,
            email_verified=True,
        )
        db.session.add(user)
        db.session.commit()
        click.echo(click.style(f"✓ Admin user created: {email}", fg="green"))

    @app.cli.command("check-health")
    def check_health():
        """Check connectivity to the database and Redis."""
        from app.extensions import db, get_redis_client

        # DB
        try:
            db.session.execute(db.text("SELECT 1"))
            click.echo(click.style("✓ Database: connected", fg="green"))
        except Exception as exc:
            click.echo(click.style(f"✗ Database: {exc}", fg="red"))

        # Redis
        try:
            r = get_redis_client()
            r.ping()
            click.echo(click.style("✓ Redis: connected", fg="green"))
        except Exception as exc:
            click.echo(click.style(f"✗ Redis: {exc}", fg="yellow"))

    @app.cli.command("purge-sessions")
    def purge_sessions():
        """Remove expired UserSession records from the database."""
        from datetime import datetime, timezone
        from app.extensions import db

        try:
            from app.models.user import User  # noqa: F401 — import to ensure metadata
            # Only purge if session model is available
            result = db.session.execute(
                db.text(
                    "DELETE FROM user_sessions WHERE expires_at < :now",
                ),
                {"now": datetime.now(timezone.utc)},
            )
            db.session.commit()
            click.echo(
                click.style(f"✓ Purged {result.rowcount} expired session(s).", fg="green")
            )
        except Exception as exc:
            click.echo(click.style(f"✗ Purge failed: {exc}", fg="red"))
