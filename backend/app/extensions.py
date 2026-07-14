"""
Flask Extensions Module
=======================
Centralized initialization of all Flask extensions.

All extensions are instantiated here *without* an app (Application Factory
pattern) and bound to the Flask application via ``init_app()`` inside the
application factory (``app/__init__.py``).

Extensions defined here
-----------------------
- ``db``        — SQLAlchemy ORM
- ``migrate``   — Flask-Migrate / Alembic
- ``jwt``       — Flask-JWT-Extended
- ``cache``     — Flask-Caching (Redis backend)
- ``limiter``   — Flask-Limiter (rate-limiting)
- ``cors``      — Flask-CORS
- ``mail``      — Flask-Mail
- ``metrics``   — PrometheusMetrics

Helpers defined here
--------------------
- ``get_redis_client()`` — singleton Redis connection
- ``create_celery_app()``  — build/configure Celery instance
- ``init_extensions()``    — wire every extension to the Flask app
"""

from __future__ import annotations

import logging
from typing import Optional

import redis as redis_lib
from celery import Celery
from flask import Flask
from flask_caching import Cache
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from prometheus_flask_exporter import PrometheusMetrics

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Extension instances  (no app bound yet)
# ---------------------------------------------------------------------------

db: SQLAlchemy = SQLAlchemy()
"""SQLAlchemy ORM instance.  Bind models to this object."""

migrate: Migrate = Migrate()
"""Flask-Migrate instance for Alembic-powered database migrations."""

jwt: JWTManager = JWTManager()
"""JWT manager.  Handles token encoding, decoding, and revocation callbacks."""

cache: Cache = Cache()
"""Redis-backed cache.  Use ``@cache.cached()`` or ``cache.get/set``."""

limiter: Limiter = Limiter(key_func=get_remote_address)
"""Rate-limiter keyed on the remote IP address."""

cors: CORS = CORS()
"""Cross-Origin Resource Sharing extension."""

mail: Mail = Mail()
"""Flask-Mail for SMTP email dispatch."""

metrics: PrometheusMetrics = PrometheusMetrics.for_app_factory()
"""Prometheus metrics exported at ``/metrics``."""

# ---------------------------------------------------------------------------
# Redis singleton
# ---------------------------------------------------------------------------

_redis_client: Optional[redis_lib.Redis] = None  # type: ignore[type-arg]


def get_redis_client() -> redis_lib.Redis:  # type: ignore[type-arg]
    """Return the shared Redis client, creating it on first call.

    Configuration is read from the Flask application config keys:
    ``REDIS_HOST``, ``REDIS_PORT``, ``REDIS_PASSWORD``, ``REDIS_DB``,
    ``REDIS_SOCKET_TIMEOUT``, and ``REDIS_SOCKET_CONNECT_TIMEOUT``.

    If those keys are not available (e.g., called outside an application
    context), the function falls back to environment variables and sensible
    defaults.

    Returns
    -------
    redis.Redis
        A thread-safe Redis client instance configured with connection pooling.

    Raises
    ------
    redis.exceptions.ConnectionError
        If the Redis server cannot be reached after the configured timeout.

    Example
    -------
    ::

        from app.extensions import get_redis_client

        r = get_redis_client()
        r.set("key", "value", ex=300)
        value = r.get("key")
    """
    global _redis_client

    if _redis_client is not None:
        return _redis_client

    import os

    try:
        # Prefer values from the active Flask application config
        from flask import current_app
        cfg = current_app.config
        host = cfg.get("REDIS_HOST", "localhost")
        port = int(cfg.get("REDIS_PORT", 6379))
        password = cfg.get("REDIS_PASSWORD") or None
        db_index = int(cfg.get("REDIS_DB", 0))
        socket_timeout = int(cfg.get("REDIS_SOCKET_TIMEOUT", 5))
        socket_connect_timeout = int(cfg.get("REDIS_SOCKET_CONNECT_TIMEOUT", 5))
    except RuntimeError:
        # No application context — fall back to environment variables
        host = os.environ.get("REDIS_HOST", "localhost")
        port = int(os.environ.get("REDIS_PORT", "6379"))
        password = os.environ.get("REDIS_PASSWORD") or None
        db_index = int(os.environ.get("REDIS_DB", "0"))
        socket_timeout = int(os.environ.get("REDIS_SOCKET_TIMEOUT", "5"))
        socket_connect_timeout = int(os.environ.get("REDIS_SOCKET_CONNECT_TIMEOUT", "5"))

    pool = redis_lib.ConnectionPool(
        host=host,
        port=port,
        password=password,
        db=db_index,
        socket_timeout=socket_timeout,
        socket_connect_timeout=socket_connect_timeout,
        decode_responses=True,
        max_connections=50,
    )

    _redis_client = redis_lib.Redis(connection_pool=pool)

    # Verify connectivity
    try:
        _redis_client.ping()
        logger.info("Redis connection established → %s:%s db=%s", host, port, db_index)
    except redis_lib.exceptions.ConnectionError as exc:
        logger.warning("Redis ping failed (non-fatal at startup): %s", exc)

    return _redis_client


# ---------------------------------------------------------------------------
# Celery factory
# ---------------------------------------------------------------------------

def create_celery_app(app: Optional[Flask] = None) -> Celery:
    """Create and configure a Celery application, optionally bound to a Flask app.

    When a Flask app is supplied the Celery task context is pushed so that
    tasks can access ``current_app``, the database session, etc.

    Parameters
    ----------
    app : Flask, optional
        The Flask application instance.  When ``None`` a bare Celery instance
        is returned using environment-variable configuration (useful for the
        Celery worker process bootstrapping before the Flask app exists).

    Returns
    -------
    Celery
        Fully configured Celery application instance.

    Notes
    -----
    Celery configuration keys (``CELERY_*``) are read from the Flask app
    config when an app is supplied, otherwise from environment variables.

    Example
    -------
    ::

        # celery_worker.py (used by the worker process)
        from app import create_app
        from app.extensions import create_celery_app

        flask_app = create_app("production")
        celery = create_celery_app(flask_app)
    """
    import os

    broker = (
        app.config.get("CELERY_BROKER_URL")
        if app
        else os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/1")
    )
    backend = (
        app.config.get("CELERY_RESULT_BACKEND")
        if app
        else os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
    )

    celery_app = Celery(
        "pcarp",
        broker=broker,
        backend=backend,
    )

    # Base configuration from the Flask app config (strip CELERY_ prefix)
    if app:
        celery_config = {
            key[len("CELERY_"):].lower(): value
            for key, value in app.config.items()
            if key.startswith("CELERY_")
        }
        celery_app.config_from_object(celery_config, namespace="")
    else:
        celery_app.conf.update(
            task_serializer="json",
            result_serializer="json",
            accept_content=["json"],
            timezone="UTC",
            enable_utc=True,
            task_track_started=True,
            task_acks_late=True,
        )

    # Autodiscover tasks from all installed apps
    celery_app.autodiscover_tasks(
        [
            "app.tasks.reports",
            "app.tasks.notifications",
            "app.tasks.risk_scoring",
            "app.tasks.data_retention",
        ],
        force=True,
    )

    if app:
        # Ensure each task runs inside a Flask application context
        class ContextTask(celery_app.Task):  # type: ignore[misc]
            """Celery task base that pushes a Flask application context."""

            abstract = True

            def __call__(self, *args: object, **kwargs: object) -> object:
                with app.app_context():
                    return super().__call__(*args, **kwargs)

        celery_app.Task = ContextTask
        logger.info("Celery configured with Flask application context support.")

    return celery_app


# ---------------------------------------------------------------------------
# JWT token revocation (blocklist) helper
# ---------------------------------------------------------------------------

def _check_if_token_revoked(jwt_header: dict, jwt_payload: dict) -> bool:  # noqa: ANN001
    """JWT blocklist callback used by Flask-JWT-Extended.

    Checks whether the token's JTI (JWT ID) has been added to the Redis-backed
    token blocklist (set at logout / password-change time).

    Parameters
    ----------
    jwt_header : dict
        Decoded JWT header.
    jwt_payload : dict
        Decoded JWT payload.

    Returns
    -------
    bool
        ``True`` if the token has been revoked and should be rejected.
    """
    jti: str = jwt_payload.get("jti", "")
    if not jti:
        return True  # Malformed token — treat as revoked

    try:
        r = get_redis_client()
        blocklist_key = f"pcarp:blocklist:{jti}"
        return r.exists(blocklist_key) == 1
    except Exception as exc:  # noqa: BLE001
        logger.error("Redis error during token revocation check: %s", exc)
        # Fail-open: do NOT block the request if Redis is temporarily down.
        # Change to ``return True`` for a fail-closed security posture.
        return False


# ---------------------------------------------------------------------------
# Master initializer
# ---------------------------------------------------------------------------

def init_extensions(app: Flask) -> None:
    """Bind all Flask extensions to the application instance.

    This function must be called inside the application factory *after*
    ``app.config`` has been populated.

    Parameters
    ----------
    app : Flask
        The Flask application instance created in the factory.

    Side Effects
    ------------
    - Initializes SQLAlchemy (``db``), Migrate, JWT, Cache, Limiter, CORS,
      Mail, and Prometheus metrics against ``app``.
    - Registers the JWT token-revocation loader that checks Redis.
    - Logs a confirmation message for each extension initialized.

    Example
    -------
    ::

        def create_app(config_name="development"):
            app = Flask(__name__)
            app.config.from_object(config_by_name[config_name])
            init_extensions(app)
            return app
    """
    # ------------------------------------------------------------------ #
    # SQLAlchemy                                                           #
    # ------------------------------------------------------------------ #
    db.init_app(app)
    logger.debug("Extension initialized: SQLAlchemy")

    # ------------------------------------------------------------------ #
    # Flask-Migrate                                                        #
    # ------------------------------------------------------------------ #
    migrate.init_app(
        app,
        db,
        directory="backend/migrations",
        render_as_batch=True,
    )
    logger.debug("Extension initialized: Flask-Migrate")

    # ------------------------------------------------------------------ #
    # JWT                                                                  #
    # ------------------------------------------------------------------ #
    jwt.init_app(app)

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header: dict, jwt_payload: dict) -> bool:
        """Delegate to the module-level revocation check."""
        return _check_if_token_revoked(jwt_header, jwt_payload)

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header: dict, jwt_payload: dict) -> tuple:
        from flask import jsonify
        return (
            jsonify(
                {
                    "success": False,
                    "error": "token_expired",
                    "message": "The access token has expired. Please refresh.",
                }
            ),
            401,
        )

    @jwt.invalid_token_loader
    def invalid_token_callback(error_string: str) -> tuple:
        from flask import jsonify
        return (
            jsonify(
                {
                    "success": False,
                    "error": "invalid_token",
                    "message": f"Token verification failed: {error_string}",
                }
            ),
            422,
        )

    @jwt.unauthorized_loader
    def missing_token_callback(error_string: str) -> tuple:
        from flask import jsonify
        return (
            jsonify(
                {
                    "success": False,
                    "error": "authorization_required",
                    "message": "Request does not contain a valid access token.",
                }
            ),
            401,
        )

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header: dict, jwt_payload: dict) -> tuple:
        from flask import jsonify
        return (
            jsonify(
                {
                    "success": False,
                    "error": "token_revoked",
                    "message": "The token has been revoked.",
                }
            ),
            401,
        )

    logger.debug("Extension initialized: Flask-JWT-Extended")

    # ------------------------------------------------------------------ #
    # Flask-Caching                                                        #
    # ------------------------------------------------------------------ #
    cache.init_app(app)
    logger.debug("Extension initialized: Flask-Caching")

    # ------------------------------------------------------------------ #
    # Flask-Limiter                                                        #
    # ------------------------------------------------------------------ #
    limiter.init_app(app)
    logger.debug("Extension initialized: Flask-Limiter")

    # ------------------------------------------------------------------ #
    # Flask-CORS                                                           #
    # ------------------------------------------------------------------ #
    cors.init_app(
        app,
        origins=app.config.get("CORS_ORIGINS", []),
        supports_credentials=app.config.get("CORS_SUPPORTS_CREDENTIALS", True),
        max_age=app.config.get("CORS_MAX_AGE", 600),
    )
    logger.debug("Extension initialized: Flask-CORS")

    # ------------------------------------------------------------------ #
    # Flask-Mail                                                           #
    # ------------------------------------------------------------------ #
    mail.init_app(app)
    logger.debug("Extension initialized: Flask-Mail")

    # ------------------------------------------------------------------ #
    # Prometheus Metrics                                                   #
    # ------------------------------------------------------------------ #
    if app.config.get("PROMETHEUS_METRICS_ENABLED", True):
        metrics.init_app(app)
        logger.debug("Extension initialized: PrometheusMetrics")
    else:
        logger.debug("PrometheusMetrics disabled via config.")

    logger.info("All Flask extensions initialized successfully.")
