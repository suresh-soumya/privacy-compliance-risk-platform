"""
Health Blueprint
================
Lightweight liveness and readiness probe endpoints consumed by Docker,
AWS ECS, and load-balancer health checks.

Routes
------
GET /health          — Basic liveness probe (no DB/Redis checks)
GET /health/ready    — Readiness probe (checks DB + Redis connectivity)
GET /health/version  — Returns application version info
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from flask import Blueprint, current_app

from app.utils.response import success_response, error_response

logger = logging.getLogger(__name__)

health_bp = Blueprint("health", __name__, url_prefix="/health")


@health_bp.route("", methods=["GET"])
@health_bp.route("/", methods=["GET"])
def liveness():
    """
    Liveness probe — confirms the Flask process is running.

    Does NOT check downstream dependencies (DB, Redis).
    Intended for Docker HEALTHCHECK and ECS liveness check.

    Responses
    ---------
    200 — Application is alive.
    """
    return success_response(
        data={
            "status": "ok",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@health_bp.route("/ready", methods=["GET"])
def readiness():
    """
    Readiness probe — checks DB and Redis connectivity.

    Returns 200 only when all downstream dependencies are reachable.
    Intended for load-balancer readiness checks before routing traffic.

    Responses
    ---------
    200 — Application is ready to serve traffic.
    503 — One or more dependencies are unreachable.
    """
    checks: dict = {}
    healthy = True

    # --- Database check ---
    try:
        from app.extensions import db
        db.session.execute(db.text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001
        logger.error("Health readiness — DB check failed: %s", exc)
        checks["database"] = f"error: {str(exc)[:100]}"
        healthy = False

    # --- Redis check ---
    try:
        from app.extensions import get_redis_client
        r = get_redis_client()
        r.ping()
        checks["redis"] = "ok"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Health readiness — Redis check failed: %s", exc)
        checks["redis"] = f"error: {str(exc)[:100]}"
        # Redis is non-fatal for basic readiness — warn but stay ready
        checks["redis_warning"] = "Redis unavailable; some features degraded"

    status_code = 200 if healthy else 503
    status_label = "ready" if healthy else "degraded"

    return success_response(
        data={
            "status": status_label,
            "checks": checks,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        status_code=status_code,
    )


@health_bp.route("/version", methods=["GET"])
def version():
    """
    Return application version and environment metadata.

    Responses
    ---------
    200 — Version info returned.
    """
    return success_response(
        data={
            "app_name": current_app.config.get(
                "APP_NAME", "Privacy Compliance & Risk Assessment Platform"
            ),
            "version": current_app.config.get("APP_VERSION", "1.0.0"),
            "environment": current_app.config.get("ENV", "development"),
            "debug": current_app.debug,
        }
    )
