"""
API Package
===========
Aggregates all v1 blueprints.

To register all API routes with the Flask application, call
``register_blueprints(app)`` from the application factory.

Adding a new API module (Phase 2+)
-----------------------------------
1. Create ``app/api/<module>/routes.py`` and ``__init__.py``.
2. Import the blueprint here.
3. Add it to ``_blueprints`` list in ``register_blueprints()``.
"""

from __future__ import annotations

import logging

from flask import Flask

from app.api.auth import auth_bp
from app.api.health import health_bp

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Blueprint registry — add Phase 2 blueprints here
# ---------------------------------------------------------------------------

_blueprints = [
    health_bp,   # GET /health/*
    auth_bp,     # POST /api/v1/auth/*
    # Phase 2 — uncomment as implemented:
    # dashboard_bp,
    # assessment_bp,
    # risk_bp,
    # compliance_bp,
    # incident_bp,
    # dsar_bp,
    # report_bp,
    # recommendation_bp,
    # admin_bp,
]


def register_blueprints(app: Flask) -> None:
    """
    Register every API blueprint with the Flask application.

    Parameters
    ----------
    app : Flask
        The application instance created in the factory.

    Notes
    -----
    All blueprints are registered with their own ``url_prefix`` set
    inside the blueprint definition itself, keeping this function
    agnostic to routing details.
    """
    for bp in _blueprints:
        app.register_blueprint(bp)
        logger.debug("Blueprint registered: %s → %s", bp.name, bp.url_prefix)

    logger.info("All %d blueprints registered.", len(_blueprints))


__all__ = ["register_blueprints", "auth_bp", "health_bp"]
